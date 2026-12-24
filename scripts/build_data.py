"""
build_data.py - Pipeline K-Means (pra-pemrosesan sampai zona rawan) yang menghasilkan data siap pakai WebGIS.

Jalankan dari root repo:
    pip install pandas numpy scikit-learn shapely
    python scripts/build_data.py --csv hotspot_kalteng_clean_2022_2026.csv --gadm gadm41_IDN_2.json

Keluaran: data/kabupaten.js, data/model.js, data/points.js
Data dibungkus sebagai variabel JS (bukan fetch JSON) agar aplikasi tetap jalan
saat index.html dibuka langsung dari disk maupun di GitHub Pages.
"""
import argparse, json, re
import numpy as np
import pandas as pd
from shapely.geometry import shape, mapping
from shapely import STRtree, points as shp_points
from sklearn.preprocessing import MinMaxScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, davies_bouldin_score

RS = 42
FEATURES = ["latitude", "longitude", "brightness", "frp"]
TIERS = ["Rendah", "Sedang", "Tinggi"]


def pretty_name(gadm_name: str) -> str:
    """GADM menyimpan NAME_2 tanpa spasi (mis. 'BaritoSelatan')."""
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", gadm_name)
    return "Kota Palangka Raya" if s == "Palangka Raya" else s


def write_js(path, var, obj):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"window.{var} = ")
        json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)
        f.write(";\n")


def prepare(csv, gadm):
    """Tahap 1-2: seleksi, filter, deduplikasi, spatial join GADM, Min-Max Scaling."""
    # Tahap 1 - Data selection
    df = pd.read_csv(csv, parse_dates=["acq_date"], low_memory=False)
    funnel = [{"tahap": "Data mentah (Archive + NRT)", "n": len(df)}]

    # Tahap 2a - Filtering
    df = df[(df["type"] == 0) & df["confidence"].isin(["n", "h"]) & (df["frp"] > 0)]
    funnel.append({"tahap": "Filter type, confidence, FRP", "n": len(df)})

    # Tahap 2b - Deduplikasi eksak
    df = df.drop_duplicates(subset=["latitude", "longitude", "acq_date", "acq_time"])
    funnel.append({"tahap": "Deduplikasi eksak", "n": len(df)})

    # Tahap 2c - Spatial join poligon GADM (point-in-polygon). Titik di luar poligon DIBUANG.
    g = json.load(open(gadm, encoding="utf-8"))
    feats = [f for f in g["features"] if f["properties"]["NAME_1"] == "KalimantanTengah"]
    names = [pretty_name(f["properties"]["NAME_2"]) for f in feats]
    geoms = [shape(f["geometry"]) for f in feats]
    tree = STRtree(geoms)
    pts = shp_points(df["longitude"].to_numpy(), df["latitude"].to_numpy())
    pi, gi = tree.query(pts, predicate="within")
    kab = np.full(len(df), None, dtype=object)
    kab[pi] = np.array(names)[gi]
    df = df.assign(kabupaten=kab).dropna(subset=["kabupaten"]).reset_index(drop=True)
    funnel.append({"tahap": "Spatial join GADM (di dalam Kalteng)", "n": len(df)})

    # Tahap 2d - Min-Max Scaling
    scaler = MinMaxScaler()
    X = scaler.fit_transform(df[FEATURES])
    return df, X, scaler, names, geoms, funnel


def intensity_class(sev):
    """Kelas intensitas klaster: titik belah pada selisih (gap) severitas terbesar.
    Pada data ini severitas membentuk dua kelompok sehingga hanya dua kelas yang
    didukung data: 'Rendah' dan 'Tinggi' (bukan tiga)."""
    order = np.argsort(sev)
    gaps = np.diff(sev[order])
    cut = int(np.argmax(gaps)) + 1
    return {int(c): ("Tinggi" if pos >= cut else "Rendah") for pos, c in enumerate(order)}


def zona_kabupaten(df, names, geoms, w=0.5):
    """Indeks Kerawanan Wilayah (IKW) per kabupaten/kota.
    IKW = w * D + (1 - w) * I, dengan
      D = peringkat persentil kepadatan hotspot (titik per 1000 km2), 0..1
      I = proporsi titik pada klaster berintensitas tinggi, 0..1
    Zona bersifat RELATIF antar kabupaten/kota di provinsi: tersil teratas = Tinggi,
    tersil tengah = Sedang, tersil terbawah = Rendah (batas pada kuantil 1/3 dan 2/3 IKW)."""
    from pyproj import Geod
    geod = Geod(ellps="WGS84")
    area = {n: abs(sum(geod.geometry_area_perimeter(p)[0] for p in (g.geoms if hasattr(g, "geoms") else [g]))) / 1e6
            for n, g in zip(names, geoms)}
    k = df.groupby("kabupaten").agg(total=("frp", "size")).reindex(names)
    k["luas_km2"] = pd.Series(area)
    k["kepadatan"] = k.total / k.luas_km2 * 1000
    k["I"] = df.assign(t=(df.intensitas == "Tinggi")).groupby("kabupaten").t.mean().reindex(names)
    k["D"] = k.kepadatan.rank(method="average").sub(1) / (len(k) - 1)
    k["IKW"] = w * k.D + (1 - w) * k.I
    q1, q2 = k.IKW.quantile([1 / 3, 2 / 3])
    k["zona"] = np.where(k.IKW >= q2, "Tinggi", np.where(k.IKW >= q1, "Sedang", "Rendah"))
    return k


def main(csv, gadm, out="data", n_points=20000):
    df, X, scaler, names, geoms, funnel = prepare(csv, gadm)

    # Tahap 3 - Elbow (jarak maksimum ke garis k=1..10)
    ks = np.arange(1, 11)
    sse = np.array([KMeans(k, random_state=RS, n_init=10).fit(X).inertia_ for k in ks])
    a, b = np.array([ks[0], sse[0]]), np.array([ks[-1], sse[-1]])
    dist = [abs((b - a)[0] * (a[1] - s) - (b - a)[1] * (a[0] - k)) / np.linalg.norm(b - a) for k, s in zip(ks, sse)]
    k_opt = int(ks[int(np.argmax(dist))])

    # Tahap 4 - K-Means final + pemetaan zona berdasarkan severitas
    km = KMeans(k_opt, random_state=RS, n_init=10).fit(X)
    df["cluster"] = km.labels_
    sev = np.array([X[km.labels_ == c, 2].mean() + X[km.labels_ == c, 3].mean() for c in range(k_opt)])
    tier = intensity_class(sev)
    df["intensitas"] = df["cluster"].map(tier)
    kz = zona_kabupaten(df, names, geoms)

    # Tahap 5 - Validasi
    rng = np.random.default_rng(RS)
    idx = rng.choice(len(df), size=min(20000, len(df)), replace=False)
    sil = float(silhouette_score(X[idx], km.labels_[idx]))
    dbi = float(davies_bouldin_score(X, km.labels_))

    cent = scaler.inverse_transform(km.cluster_centers_)
    clusters = []
    for c in range(k_opt):
        sub = df[df.cluster == c]
        clusters.append({
            "id": c, "intensitas": tier[c], "severitas": round(float(sev[c]), 4),
            "jumlah": int(len(sub)), "lat": round(cent[c, 0], 4), "lon": round(cent[c, 1], 4),
            "brightness": round(float(sub.brightness.mean()), 2), "frp": round(float(sub.frp.mean()), 2),
        })

    # Tahap 6 - Profil per kabupaten (zona dominan = klaster mayoritas)
    props = {}
    for name, sub in df.groupby("kabupaten"):
        cc = sub.cluster.value_counts()
        dom = int(cc.idxmax())
        props[name] = {
            "nama": name, "total": int(len(sub)), "klaster_dominan": dom, "zona": kz.loc[name, "zona"],
            "kepadatan": round(float(kz.loc[name, "kepadatan"]), 1), "luas_km2": round(float(kz.loc[name, "luas_km2"]), 1),
            "pct_intensitas_tinggi": round(float(kz.loc[name, "I"]) * 100, 1), "ikw": round(float(kz.loc[name, "IKW"]), 3),
            "frp_total": round(float(sub.frp.sum()), 2),
            "brightness_mean": round(float(sub.brightness.mean()), 2),
            "per_klaster": [int(cc.get(c, 0)) for c in range(k_opt)],
            "per_tahun": {int(y): int(n) for y, n in sub.year.value_counts().sort_index().items()},
        }
    gj = {"type": "FeatureCollection", "features": []}
    for name, geom in zip(names, geoms):
        gj["features"].append({"type": "Feature", "properties": props.get(name, {"nama": name, "total": 0}),
                               "geometry": mapping(geom.simplify(0.004, preserve_topology=True))})

    years = sorted(df.year.unique().tolist())
    monthly = {int(y): [int(((df.year == y) & (df.month == m)).sum()) for m in range(1, 13)] for y in years}

    model = {
        "funnel": funnel, "k_opt": k_opt, "sse": [round(float(s), 2) for s in sse],
        "silhouette": round(sil, 4), "dbi": round(dbi, 4), "inertia": round(float(km.inertia_), 2),
        "clusters": clusters, "bulanan": monthly,
        "periode": [str(df.acq_date.min().date()), str(df.acq_date.max().date())],
    }

    import os
    if os.path.exists("hasil/evaluasi.json"):
        ev = json.load(open("hasil/evaluasi.json"))
        model["per_k"] = ev["per_k"]; model["stabilitas"] = ev["stabilitas"]
    # Sampel titik untuk heatmap & layer titik: [lat, lon, cluster, year, month, frp]
    s = df.sample(min(n_points, len(df)), random_state=RS)
    pts_out = s[["latitude", "longitude", "cluster", "year", "month", "frp"]].round(
        {"latitude": 4, "longitude": 4, "frp": 1}).values.tolist()
    pts_out = [[r[0], r[1], int(r[2]), int(r[3]), int(r[4]), r[5]] for r in pts_out]

    write_js(f"{out}/kabupaten.js", "KAB_GEOJSON", gj)
    write_js(f"{out}/model.js", "MODEL", model)
    write_js(f"{out}/points.js", "POINTS", pts_out)
    print(json.dumps({k: model[k] for k in ["funnel", "k_opt", "silhouette", "dbi"]}, indent=1))
    print("intensitas:", tier)
    print(kz.round(3).sort_values("IKW", ascending=False).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--gadm", required=True)
    ap.add_argument("--out", default="data")
    ap.add_argument("--points", type=int, default=20000)
    a = ap.parse_args()
    main(a.csv, a.gadm, a.out, a.points)
