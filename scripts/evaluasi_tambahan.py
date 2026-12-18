"""
evaluasi_tambahan.py - Analisis pendukung validitas (Bab IV): Silhouette/DBI per k,
kestabilan seed (ARI), ablasi fitur, sensitivitas data NRT, dan pembanding kepadatan.

    python scripts/evaluasi_tambahan.py --csv hotspot.csv --gadm gadm41_IDN_2.json --out hasil

Keluaran: hasil/evaluasi.json
"""
import argparse, json, os
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.stats import spearmanr
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score, davies_bouldin_score
from build_data import prepare, intensity_class, zona_kabupaten, FEATURES, RS

K = 4


def fit(X, k=K, seed=RS):
    return KMeans(k, random_state=seed, n_init=10).fit(X)


def sil(X, lab, idx):
    return float(silhouette_score(X[idx], lab[idx]))


def geodesic_area_km2(geom):
    from pyproj import Geod
    g = Geod(ellps="WGS84")
    return abs(sum(g.geometry_area_perimeter(p)[0] for p in (geom.geoms if hasattr(geom, "geoms") else [geom]))) / 1e6


def main(csv, gadm, out):
    os.makedirs(out, exist_ok=True)
    df, X, scaler, names, geoms, funnel = prepare(csv, gadm)
    rng = np.random.default_rng(RS)
    idx = rng.choice(len(df), 20000, replace=False)
    res = {"n": len(df)}

    # 1. Silhouette dan DBI untuk setiap k
    per_k = []
    for k in range(2, 11):
        m = fit(X, k)
        per_k.append({"k": k, "sse": float(m.inertia_), "silhouette": sil(X, m.labels_, idx),
                      "dbi": float(davies_bouldin_score(X, m.labels_))})
    res["per_k"] = per_k

    ref = fit(X)
    lab = ref.labels_
    # 2. Kestabilan terhadap seed
    aris, sses = [], []
    for s in range(10):
        m = fit(X, K, s)
        aris.append(float(adjusted_rand_score(lab, m.labels_))); sses.append(float(m.inertia_))
    res["stabilitas"] = {"ari_min": min(aris), "ari_mean": float(np.mean(aris)), "sse_min": min(sses), "sse_max": max(sses)}

    # 3. Ablasi fitur (k = 4), ARI terhadap konfigurasi penuh
    lat, lon = df.latitude.to_numpy(), df.longitude.to_numpy()
    R = max(np.ptp(lat), np.ptp(lon))
    iso = np.c_[(lat - lat.min()) / R, (lon - lon.min()) / R, X[:, 2], X[:, 3]]  # skala spasial isotropik
    sets = {"Penuh (lat, lon, brightness, FRP)": X, "Hanya spasial (lat, lon)": X[:, :2],
            "Hanya intensitas (brightness, FRP)": X[:, 2:], "Penuh dengan skala spasial isotropik": iso}
    abl = []
    for nama, M in sets.items():
        m = fit(M)
        abl.append({"konfigurasi": nama, "silhouette": sil(M, m.labels_, idx), "dbi": float(davies_bouldin_score(M, m.labels_)),
                    "ari_vs_penuh": float(adjusted_rand_score(lab, m.labels_))})
    res["ablasi"] = abl

    # 4. Sensitivitas data NRT: model hanya dari data Archive (standard processing)
    is_arch = (df.data_source == "Archive").to_numpy()
    ma = fit(X[is_arch])
    lab_a_all = ma.predict(X)
    cost = np.linalg.norm(ma.cluster_centers_[:, None] - ref.cluster_centers_[None], axis=2)
    r, c = linear_sum_assignment(cost)
    res["nrt"] = {"n_archive": int(is_arch.sum()), "n_nrt": int((~is_arch).sum()),
                  "ari_pada_titik_archive": float(adjusted_rand_score(lab[is_arch], lab_a_all[is_arch])),
                  "ari_pada_titik_nrt": float(adjusted_rand_score(lab[~is_arch], lab_a_all[~is_arch])),
                  "geser_centroid_maks": float(cost[r, c].max()),
                  "silhouette_archive": sil(X[is_arch], ma.labels_, rng.choice(is_arch.sum(), 20000, replace=False))}

    # 5. Zona rawan kabupaten (IKW), pembanding, dan sensitivitas bobot
    sev = np.array([X[lab == c, 2].mean() + X[lab == c, 3].mean() for c in range(K)])
    tier = intensity_class(sev)
    df["cluster"] = lab; df["intensitas"] = df.cluster.map(tier)
    kz = zona_kabupaten(df, names, geoms)
    kab = df.groupby("kabupaten").agg(frp_total=("frp", "sum"), brightness=("brightness", "mean"), frp_mean=("frp", "mean")).reindex(names)
    kab = kz.join(kab)
    kab["klaster_dominan"] = df.groupby("kabupaten").cluster.agg(lambda s: s.value_counts().idxmax()).reindex(names)
    q1, q2 = kab.kepadatan.quantile([1 / 3, 2 / 3])
    kab["zona_kepadatan"] = np.where(kab.kepadatan >= q2, "Tinggi", np.where(kab.kepadatan >= q1, "Sedang", "Rendah"))
    q1t, q2t = kab.total.quantile([1 / 3, 2 / 3])
    kab["zona_jumlah"] = np.where(kab.total >= q2t, "Tinggi", np.where(kab.total >= q1t, "Sedang", "Rendah"))
    sens = {}
    for w in (0.3, 0.4, 0.5, 0.6, 0.7):
        z = zona_kabupaten(df, names, geoms, w).zona
        sens[str(w)] = {"sama_dengan_w05": float((z == kab.zona).mean()), "zona": z.to_dict()}
    res["sensitivitas_bobot"] = sens
    res["pembanding"] = {"kesesuaian_ikw_vs_kepadatan": float((kab.zona == kab.zona_kepadatan).mean()),
                         "kesesuaian_ikw_vs_jumlah": float((kab.zona == kab.zona_jumlah).mean()),
                         "spearman_ikw_vs_total": float(spearmanr(kab.IKW, kab.total).statistic),
                         "spearman_ikw_vs_kepadatan": float(spearmanr(kab.IKW, kab.kepadatan).statistic)}
    res["kabupaten"] = kab.reset_index().rename(columns={"index": "kabupaten"}).round(3).to_dict("records")

    # 6. Musiman: porsi Agustus-Oktober per tahun dan komposisi klaster per tahun
    res["musim"] = {int(y): float(s.month.between(8, 10).mean() * 100) for y, s in df.groupby("year")}
    res["klaster_tahun"] = {str(y): [int(v) for v in s.cluster.value_counts().reindex(range(K), fill_value=0)] for y, s in df.groupby("year")}
    res["sev"] = [float(v) for v in sev]; res["tier"] = {str(k): v for k, v in tier.items()}
    res["klaster"] = [{"id": c, "n": int((lab == c).sum()), "brightness": float(df.brightness[lab == c].mean()), "frp": float(df.frp[lab == c].mean()),
                       "lat": float(df.latitude[lab == c].mean()), "lon": float(df.longitude[lab == c].mean()), "intensitas": tier[c]} for c in range(K)]
    json.dump(res, open(f"{out}/evaluasi.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ["pembanding", "sensitivitas_bobot", "tier"]}, indent=1, ensure_ascii=False))
    print(json.dumps(res["per_k"], indent=0)[:900])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--gadm", required=True); ap.add_argument("--out", default="hasil")
    a = ap.parse_args(); main(a.csv, a.gadm, a.out)
