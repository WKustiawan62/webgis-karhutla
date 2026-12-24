"""
validasi_eksternal.py - validasi eksternal IKW dan jumlah titik terhadap luas kebakaran SiPongi+ per kabupaten/kota.

    python scripts/validasi_eksternal.py --csv hotspot.csv --gadm gadm41_IDN_2.json --xlsx luas-karhutla-kota.xlsx --cutoff 2026-08-01

Catatan periode: data SiPongi 2026 hanya sampai tanggal --cutoff (kondisi saat unduhan). Karena itu
titik panas dan IKW dihitung ulang pada periode yang sama (klaster tetap, tidak dilatih ulang).
"""
import argparse, json, os, re
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.cluster import KMeans
from build_data import prepare, intensity_class, zona_kabupaten, RS

K = 4
norm = lambda s: re.sub(r"^(kabupaten|kota)\s+", "", str(s).strip().lower())
num = lambda v: float(str(v).replace(".", "").replace(",", ".")) if isinstance(v, str) else float(v)


def baca_sipongi(path):
    d = pd.read_excel(path, dtype=object)
    d = d.rename(columns={c: str(c) for c in d.columns})
    d = d[d.Kabupaten.astype(str).str.strip().str.lower() != "total"]   # buang baris total
    long = d.melt(id_vars=["Kode Wilayah", "Kabupaten"], var_name="tahun", value_name="ha")
    long["ha"] = long.ha.map(num); long["tahun"] = long.tahun.astype(int); long["key"] = long.Kabupaten.map(norm)
    return long


def rho(x, y, ci=False):
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = spearmanr(x, y); out = {"n": int(len(x)), "rho": round(float(r.statistic), 3), "p": round(float(r.pvalue), 3)}
    if ci:  # selang kepercayaan 95% bootstrap (resampling kabupaten)
        rng = np.random.default_rng(RS); b = []
        for _ in range(4000):
            i = rng.integers(0, len(x), len(x))
            if len(set(x[i])) > 1 and len(set(y[i])) > 1: b.append(spearmanr(x[i], y[i]).statistic)
        out["ci95"] = [round(float(np.percentile(b, 2.5)), 2), round(float(np.percentile(b, 97.5)), 2)]
    return out


def main(csv, gadm, xlsx, cutoff, out):
    df, X, scaler, names, geoms, funnel = prepare(csv, gadm)
    lab = KMeans(K, random_state=RS, n_init=10).fit(X).labels_
    sev = np.array([X[lab == c, 2].mean() + X[lab == c, 3].mean() for c in range(K)])
    df["cluster"] = lab; df["intensitas"] = df.cluster.map(intensity_class(sev)); df["key"] = df.kabupaten.map(norm)
    sp = baca_sipongi(xlsx); cut = pd.Timestamp(cutoff)
    miss = sorted(set(sp.key) - set(df.key))
    assert not miss, f"nama tidak cocok: {miss}"
    prov = sp.groupby("tahun").ha.sum()
    res = {"cutoff": cutoff, "sipongi_total_per_tahun": {int(k): round(v, 2) for k, v in prov.items()}}

    ha_kum = sp.groupby("key").ha.sum()                       # 2022 s.d. cutoff 2026
    ha_2225 = sp[sp.tahun <= 2025].groupby("key").ha.sum()    # tahun penuh saja
    sub = df[df.acq_date <= cut]; sub25 = df[df.year <= 2025]
    ikw_all = zona_kabupaten(df, names, geoms).set_axis([norm(n) for n in names])
    ikw_m = zona_kabupaten(sub, names, geoms).set_axis([norm(n) for n in names])
    ikw_25 = zona_kabupaten(sub25, names, geoms).set_axis([norm(n) for n in names])
    k = pd.DataFrame({"ha_kum": ha_kum, "ha_2225": ha_2225, "titik_m": sub.groupby("key").size(), "titik_25": sub25.groupby("key").size(),
                      "titik_all": df.groupby("key").size(), "ikw_all": ikw_all.IKW, "ikw_m": ikw_m.IKW, "ikw_25": ikw_25.IKW, "luas": ikw_all.luas_km2})
    k["ha_km2"] = k.ha_kum / k.luas * 1000; k["tp_km2"] = k.titik_m / k.luas * 1000
    R = {}
    R["A. IKW (seluruh periode) vs luas terbakar 2022-cutoff"] = rho(k.ikw_all, k.ha_kum)
    R["B. IKW (periode sepadan) vs luas terbakar 2022-cutoff"] = rho(k.ikw_m, k.ha_kum, True)
    R["C. Jumlah titik (periode sepadan) vs luas terbakar 2022-cutoff"] = rho(k.titik_m, k.ha_kum, True)
    R["H. Komponen D (peringkat kepadatan) vs luas terbakar"] = rho(ikw_m.D.values, k.ha_kum.reindex(ikw_m.index).values)
    R["I. Komponen I (proporsi intensitas tinggi) vs luas terbakar"] = rho(ikw_m.I.values, k.ha_kum.reindex(ikw_m.index).values)
    R["D. IKW 2022-2025 vs luas terbakar 2022-2025"] = rho(k.ikw_25, k.ha_2225)
    R["E. Jumlah titik 2022-2025 vs luas terbakar 2022-2025"] = rho(k.titik_25, k.ha_2225)
    R["F. Kepadatan titik vs luas terbakar per 1.000 km2 (periode sepadan)"] = rho(k.tp_km2, k.ha_km2)
    # tanpa 2023 (uji ketahanan: 2023 menyumbang sebagian besar luas kebakaran)
    sub_x = sub[sub.year != 2023]; k["titik_x"] = sub_x.groupby("key").size()
    k["ha_x"] = sp[sp.tahun != 2023].groupby("key").ha.sum(); ikw_x = zona_kabupaten(sub_x, names, geoms).set_axis([norm(n) for n in names])
    R["J. Tanpa 2023: IKW vs luas kebakaran"] = rho(ikw_x.IKW.values, k.ha_x.reindex(ikw_x.index).values)
    R["K. Tanpa 2023: jumlah titik vs luas kebakaran"] = rho(k.titik_x, k.ha_x)
    R["L. Tanpa 2023: kepadatan titik vs luas kebakaran per 1.000 km2"] = rho(ikw_x.kepadatan.values, (k.ha_x.reindex(ikw_x.index) / ikw_x.luas_km2).values)
    # per tahun (n = 14 tiap tahun) dan gabungan
    pt = df.groupby(["key", "year"]).size().rename("titik").reset_index().rename(columns={"year": "tahun"})
    pt_m = sub.groupby(["key", "year"]).size().rename("titik").reset_index().rename(columns={"year": "tahun"})
    for y in range(2022, 2027):
        g = sp[sp.tahun == y].merge(pt_m if y == 2026 else pt, on=["key", "tahun"], how="left").fillna({"titik": 0})
        R[f"G. Per tahun {y}: titik vs luas terbakar"] = rho(g.titik, g.ha)
    res["korelasi"] = R; res["data"] = k.round(3).reset_index().rename(columns={"index": "key"}).to_dict("records")
    res["ikw_zona_all"] = ikw_all.zona.to_dict()
    os.makedirs(out, exist_ok=True); json.dump(res, open(f"{out}/validasi_eksternal.json", "w"), indent=1, ensure_ascii=False)
    print("SiPongi total per tahun (14 kab):", res["sipongi_total_per_tahun"], "| porsi 2023:", round(prov[2023] / prov.sum() * 100, 1), "%")
    for kk, v in R.items(): print(f"{kk:72s} n={v['n']} rho={v['rho']:+.3f} p={v['p']:.3f}", v.get('ci95', ''))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True); ap.add_argument("--gadm", required=True); ap.add_argument("--xlsx", required=True)
    ap.add_argument("--cutoff", default="2026-08-01"); ap.add_argument("--out", default="hasil")
    a = ap.parse_args(); main(a.csv, a.gadm, a.xlsx, a.cutoff, a.out)
