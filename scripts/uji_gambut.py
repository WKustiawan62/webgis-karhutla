"""
uji_gambut.py - uji hipotesis gambut: persentase gambut per kabupaten/kota (raster biner 1 = gambut)
dan perbandingan intensitas titik panas di gambut dan non-gambut.

    python scripts/uji_gambut.py --csv hotspot.csv --gadm gadm41_IDN_2.json --xlsx luas-karhutla-kota.xlsx \
        --tif 10N_110E.tif 00N_110E.tif --cutoff 2026-07-31
"""
import argparse, json
import numpy as np, pandas as pd, rasterio
from rasterio.windows import from_bounds
from rasterio.features import geometry_mask
from scipy.stats import mannwhitneyu
from sklearn.cluster import KMeans
from build_data import prepare, intensity_class, zona_kabupaten, RS
from validasi_eksternal import baca_sipongi, norm, rho

K = 4


def baca_jendela(tifs, bounds):
    """Muat jendela raster yang menutupi bounds dari tiap ubin; kembalikan daftar (array, transform)."""
    out = []
    for p in tifs:
        with rasterio.open(p) as r:
            b = r.bounds
            w = (max(bounds[0], b.left), max(bounds[1], b.bottom), min(bounds[2], b.right), min(bounds[3], b.top))
            if w[0] >= w[2] or w[1] >= w[3]: continue
            win = from_bounds(*w, r.transform).round_offsets().round_lengths()
            out.append((r.read(1, window=win), r.window_transform(win), w))
    return out


def main(csv, gadm, xlsx, tifs, cutoff, out):
    df, X, sc, names, geoms, _ = prepare(csv, gadm)
    lab = KMeans(K, random_state=RS, n_init=10).fit(X).labels_
    sev = np.array([X[lab == c, 2].mean() + X[lab == c, 3].mean() for c in range(K)])
    df["intensitas"] = pd.Series(lab).map(intensity_class(sev)).values; df["key"] = df.kabupaten.map(norm)
    allb = [min(g.bounds[0] for g in geoms), min(g.bounds[1] for g in geoms), max(g.bounds[2] for g in geoms), max(g.bounds[3] for g in geoms)]
    wins = baca_jendela(tifs, allb)

    # 1. persentase gambut per kabupaten/kota (piksel di dalam poligon)
    share = {}
    for n, g in zip(names, geoms):
        pe = tot = 0
        for arr, tr, w in wins:
            m = ~geometry_mask([g], out_shape=arr.shape, transform=tr, all_touched=False)
            pe += int((arr[m] == 1).sum()); tot += int(m.sum())
        share[norm(n)] = pe / tot * 100 if tot else np.nan
    # 2. nilai gambut pada lokasi titik panas
    pk = np.zeros(len(df), dtype=np.int8)
    for arr, tr, w in wins:
        col = ((df.longitude.to_numpy() - tr.c) / tr.a).astype(int); row = ((df.latitude.to_numpy() - tr.f) / tr.e).astype(int)
        ok = (row >= 0) & (row < arr.shape[0]) & (col >= 0) & (col < arr.shape[1])
        pk[ok] = np.maximum(pk[ok], arr[row[ok], col[ok]])
    df["gambut"] = pk
    res = {"cutoff": cutoff, "persen_gambut_kab": {k: round(v, 1) for k, v in share.items()}, "persen_gambut_total": round(float(np.nanmean(list(share.values()))), 1)}

    # 3. perbandingan intensitas titik di gambut vs non-gambut (seluruh periode)
    g1, g0 = df[df.gambut == 1], df[df.gambut == 0]
    comp = {"n_gambut": int(len(g1)), "n_non": int(len(g0)), "persen_titik_di_gambut": round(len(g1) / len(df) * 100, 1)}
    for v in ["frp", "brightness"]:
        u = mannwhitneyu(g1[v], g0[v]); cles = u.statistic / (len(g1) * len(g0))   # peluang titik gambut > non-gambut
        comp[v] = {"median_gambut": round(float(g1[v].median()), 2), "median_non": round(float(g0[v].median()), 2), "peluang_gambut_lebih_tinggi": round(float(cles), 3)}
    comp["persen_intensitas_tinggi"] = {"gambut": round((g1.intensitas == "Tinggi").mean() * 100, 1), "non": round((g0.intensitas == "Tinggi").mean() * 100, 1)}
    res["perbandingan_titik"] = comp

    # 4. korelasi tingkat kabupaten/kota (periode sepadan SiPongi+)
    sp = baca_sipongi(xlsx); idx = [norm(n) for n in names]; ha = sp.groupby("key").ha.sum().reindex(idx)
    d = df[df.acq_date <= pd.Timestamp(cutoff)]; kz = zona_kabupaten(d, names, geoms).set_axis(idx); n_t = d.groupby("key").size().reindex(idx)
    gs = pd.Series(share).reindex(idx); pt_gambut = d.groupby("key").gambut.mean().reindex(idx) * 100
    R = {"gambut% vs luas kebakaran per 1.000 km2": rho(gs, ha / kz.luas_km2),
         "gambut% vs luas kebakaran per titik": rho(gs, ha / n_t),
         "gambut% vs proporsi intensitas tinggi (I)": rho(gs, kz.I),
         "gambut% vs rerata FRP": rho(gs, d.groupby("key").frp.mean().reindex(idx)),
         "gambut% vs kepadatan titik": rho(gs, kz.kepadatan),
         "titik di gambut% vs luas kebakaran per titik": rho(pt_gambut, ha / n_t)}
    res["korelasi_kabupaten"] = R
    res["tabel"] = pd.DataFrame({"gambut_pct": gs.round(1), "titik_di_gambut_pct": pt_gambut.round(1), "ha": ha.round(0), "ha_per_titik": (ha / n_t).round(1), "I_pct": (kz.I * 100).round(0)}).reset_index().rename(columns={"index": "key"}).to_dict("records")
    json.dump(res, open(f"{out}/uji_gambut.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ["persen_gambut_total", "perbandingan_titik", "korelasi_kabupaten"]}, indent=1, ensure_ascii=False))
    print(pd.DataFrame(res["tabel"]).sort_values("gambut_pct", ascending=False).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--gadm", required=True); ap.add_argument("--xlsx", required=True)
    ap.add_argument("--tif", nargs="+", required=True); ap.add_argument("--cutoff", default="2026-07-31"); ap.add_argument("--out", default="hasil")
    a = ap.parse_args(); main(a.csv, a.gadm, a.xlsx, a.tif, a.cutoff, a.out)
