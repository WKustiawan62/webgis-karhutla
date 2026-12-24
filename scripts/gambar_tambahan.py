"""gambar_tambahan.py - gambar sebaran titik panas (Latar Belakang) dan diagram tahapan K-Means (Metodologi)."""
import argparse, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from build_data import prepare

plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 9})


def batas(ax, geoms):
    for g in geoms:
        for p in (g.geoms if hasattr(g, "geoms") else [g]):
            x, y = p.exterior.xy; ax.plot(x, y, color="#9a9a9a", lw=.5)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values(): s.set_visible(False)


def sebaran(df, geoms, out):
    fig, axs = plt.subplots(3, 2, figsize=(6.2, 8.2)); axs = axs.ravel()
    for ax, y in zip(axs, range(2022, 2027)):
        d = df[df.year == y]; batas(ax, geoms)
        ax.scatter(d.longitude, d.latitude, s=1.2, c="#d7301f", alpha=.35, edgecolor="none")
        ax.set_title(f"{y}{' (s.d. 9 Des)' if y == 2026 else ''}: {len(d):,} titik".replace(",", "."), fontsize=9)
    ax = axs[5]; batas(ax, geoms)
    hb = ax.hexbin(df.longitude, df.latitude, gridsize=45, bins="log", cmap="YlOrRd", mincnt=1, linewidths=0)
    ax.set_title(f"2022-2026: kepadatan ({len(df):,} titik)".replace(",", "."), fontsize=9)
    cb = fig.colorbar(hb, ax=ax, fraction=.046, pad=.02); cb.set_label("Jumlah titik (skala log)", fontsize=7); cb.ax.tick_params(labelsize=7)
    fig.tight_layout(); fig.savefig(out, dpi=200, bbox_inches="tight"); plt.close(fig)


def kotak(ax, x, y, w, h, teks, fc, fs=9.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc=fc, ec="#1f3a5f", lw=1.2))
    ax.text(x + w / 2, y + h / 2, teks, ha="center", va="center", fontsize=fs)


def alur(out):
    steps = ["1. Pengumpulan data\nNASA FIRMS VIIRS NOAA-20 dan batas GADM",
             "2. Pra-pemrosesan data\nFilter, deduplikasi, spatial join, normalisasi Min-Max",
             "3. Penentuan jumlah klaster\nElbow Method, Silhouette Score, Davies-Bouldin Index",
             "4. Pemodelan K-Means\nFitur: latitude, longitude, brightness, FRP",
             "5. Evaluasi klaster\nSilhouette, DBI, kestabilan inisialisasi, sensitivitas data NRT",
             "6. Penentuan zona rawan\nProfil klaster dan Indeks Kerawanan Wilayah (IKW)",
             "7. Implementasi dan pengujian WebGIS\nLeaflet.js, Chart.js, uji black-box dan SUS"]
    fig, ax = plt.subplots(figsize=(6.2, 7.9)); ax.set_xlim(0, 10); ax.set_ylim(0, 13.6); ax.axis("off")
    y = 12.2
    for i, s in enumerate(steps):
        kotak(ax, 0.5, y, 9, 1.25, s, "#fdecc8" if i == 6 else "#e8eef7")
        if i < 6: ax.annotate("", xy=(5, y - 0.45), xytext=(5, y), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.2))
        y -= 1.85
    fig.savefig(out, dpi=200, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--gadm", required=True); ap.add_argument("--out", default="hasil/gambar")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    df, X, sc, names, geoms, f = prepare(a.csv, a.gadm)
    sebaran(df, geoms, f"{a.out}/sebaran_titik.png"); alur(f"{a.out}/alur_kmeans.png"); print("ok")
