"""buat_gambar.py - membuat gambar Bab III dan IV (jalankan setelah evaluasi_tambahan.py)."""
import json, sys
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon as MPoly, Patch
from sklearn.cluster import KMeans
from build_data import prepare, intensity_class, zona_kabupaten, RS

OUT = "hasil/gambar"; plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
ZC = {"Tinggi": "#d7301f", "Sedang": "#f59e0b", "Rendah": "#6b9e4f"}; CC = ["#e8622c", "#2b83ba", "#7b3294", "#1a9641"]
csv, gadm = sys.argv[1], sys.argv[2]
ev = json.load(open("hasil/evaluasi.json")); M = json.loads(open("data/model.js").read().split("=", 1)[1].rstrip().rstrip(";"))

def box(ax, x, y, w, h, t, fc="#f3efe9", fs=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", fc=fc, ec="#333", lw=1)); ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=fs)
def arrow(ax, x1, y1, x2, y2): ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.2))

# Alur KDD
fig, ax = plt.subplots(figsize=(7.2, 5.6)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 12)
st = ["1. Seleksi Data\nNASA FIRMS VIIRS NOAA-20\n1 Jan 2022 - 9 Des 2026 (296.215)", "2. Pra-pemrosesan\nFilter, deduplikasi, spatial join GADM,\nMin-Max Scaling (211.596)", "3. Penentuan k\nElbow, Silhouette dan DBI untuk k = 2 sampai 10", "4. Pemodelan K-Means\nKlaster, kelas intensitas,\nIndeks Kerawanan Wilayah (IKW)", "5. Evaluasi dan Interpretasi\nKestabilan seed, ablasi fitur, sensitivitas NRT,\nvalidasi eksternal", "6. Implementasi WebGIS\nLeaflet, Chart.js, GitHub Pages; uji black-box dan SUS"]
for i, t in enumerate(st):
    y = 10.2 - i * 2.0; box(ax, 1.2, y, 7.6, 1.5, t, "#fde9d9" if i in (3,) else "#f3efe9")
    if i < 5: arrow(ax, 5, y, 5, y - 0.5)
plt.savefig(f"{OUT}/alur_kdd.png", dpi=200, bbox_inches="tight"); plt.close()

# Kerangka berpikir
fig, ax = plt.subplots(figsize=(7.2, 4.4)); ax.axis("off"); ax.set_xlim(0, 12); ax.set_ylim(0, 8)
box(ax, 0.2, 2.2, 3.4, 3.6, "PERMASALAHAN\nKarhutla berulang di Kalteng;\ntitik panas belum menjadi\nzonasi yang terukur dan\ndapat dipertanggungjawabkan", "#fde9d9")
box(ax, 4.3, 2.2, 3.4, 3.6, "TEORI\nKDD, K-Means, Elbow,\nSilhouette dan DBI,\nnormalisasi Min-Max,\nindeks kerawanan, WebGIS", "#e8f0f8")
box(ax, 8.4, 2.2, 3.4, 3.6, "SOLUSI\nZonasi berbasis klaster\ndan IKW yang tervalidasi,\ndisajikan melalui WebGIS\ninteraktif dan reproduktif", "#e6f2e2")
arrow(ax, 3.7, 4, 4.2, 4); arrow(ax, 7.8, 4, 8.3, 4)
plt.savefig(f"{OUT}/kerangka.png", dpi=200, bbox_inches="tight"); plt.close()

# Arsitektur WebGIS
fig, ax = plt.subplots(figsize=(7.2, 3.6)); ax.axis("off"); ax.set_xlim(0, 12); ax.set_ylim(0, 6)
box(ax, 0.2, 2.2, 2.6, 1.8, "CSV hotspot\nNASA FIRMS\n+ batas GADM", "#f3efe9"); box(ax, 3.6, 2.2, 2.6, 1.8, "Skrip Python\nbuild_data.py\nevaluasi_tambahan.py", "#fde9d9")
box(ax, 7.0, 2.2, 2.2, 1.8, "Berkas data\ndata/*.js", "#f3efe9"); box(ax, 9.8, 2.2, 2.0, 1.8, "Peta, grafik,\ntabel (browser)", "#e6f2e2")
for a, b in [(2.9, 3.5), (6.3, 6.9), (9.3, 9.7)]: arrow(ax, a, 3.1, b, 3.1)
ax.text(6, 5.0, "Hosting statis GitHub Pages (tanpa server aplikasi)", ha="center", fontsize=10, style="italic")
ax.text(6, 1.0, "Leaflet.js, Leaflet.heat, Chart.js, Tailwind CSS, Lucide Icons", ha="center", fontsize=9)
plt.savefig(f"{OUT}/arsitektur_web.png", dpi=200, bbox_inches="tight"); plt.close()

# Elbow & silhouette per k
ks = list(range(1, 11)); sse = M["sse"]
fig, ax = plt.subplots(figsize=(6.2, 3.8)); ax.plot(ks, sse, "-o", color="#7570b3"); ax.scatter([4], [sse[3]], s=200, facecolor="none", edgecolor="#d95f02", lw=2)
ax.set_xlabel("Jumlah klaster (k)"); ax.set_ylabel("SSE"); ax.set_xticks(ks); ax.grid(alpha=.3); plt.savefig(f"{OUT}/elbow.png", dpi=200, bbox_inches="tight"); plt.close()
pk = ev["per_k"]; fig, ax = plt.subplots(figsize=(6.2, 3.8)); k2 = [d["k"] for d in pk]
ax.plot(k2, [d["silhouette"] for d in pk], "-o", color="#1a9641", label="Silhouette (kiri)"); ax.set_xlabel("Jumlah klaster (k)"); ax.set_ylabel("Silhouette"); ax.set_xticks(k2)
a2 = ax.twinx(); a2.plot(k2, [d["dbi"] for d in pk], "-s", color="#d95f02", label="Davies-Bouldin (kanan)"); a2.set_ylabel("Davies-Bouldin"); a2.spines["right"].set_visible(True)
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = a2.get_legend_handles_labels(); ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8); ax.grid(alpha=.3)
plt.savefig(f"{OUT}/silhouette_k.png", dpi=200, bbox_inches="tight"); plt.close()

# Model, sebaran klaster, peta zona, IKW, bulanan
df, X, sc, names, geoms, _ = prepare(csv, gadm)
km = KMeans(4, random_state=RS, n_init=10).fit(X); lab = km.labels_; df["cluster"] = lab
sev = np.array([X[lab == c, 2].mean() + X[lab == c, 3].mean() for c in range(4)]); tier = intensity_class(sev); df["intensitas"] = df.cluster.map(tier)
kz = zona_kabupaten(df, names, geoms); cen = sc.inverse_transform(km.cluster_centers_)
s = df.sample(20000, random_state=RS)
fig, ax = plt.subplots(figsize=(6.4, 5.4))
for c in range(4): m = s.cluster == c; ax.scatter(s.longitude[m], s.latitude[m], s=3, alpha=.4, color=CC[c], label=f"Klaster {c} ({tier[c]})")
ax.scatter(cen[:, 1], cen[:, 0], marker="X", s=150, c="k", edgecolor="w", zorder=5)
for c in range(4): ax.text(cen[c, 1], cen[c, 0] + .12, f"K{c}", ha="center", fontweight="bold")
ax.set_xlabel("Bujur"); ax.set_ylabel("Lintang"); ax.legend(markerscale=4, fontsize=8, loc="lower left"); plt.savefig(f"{OUT}/sebaran_klaster.png", dpi=200, bbox_inches="tight"); plt.close()
fig, ax = plt.subplots(figsize=(6.4, 5.4))
for n, g in zip(names, geoms):
    for p in (g.geoms if hasattr(g, "geoms") else [g]): ax.add_patch(MPoly(np.array(p.exterior.coords), fc=ZC[kz.loc[n, "zona"]], ec="white", lw=.8, alpha=.85))
    pt = g.representative_point(); ax.text(pt.x, pt.y, n.replace("Kota ", "").replace(" ", "\n", 1), ha="center", va="center", fontsize=6.5)
ax.autoscale_view(); ax.set_xlim(110.6, 116.0); ax.set_ylim(-3.7, 0.1); ax.set_aspect("equal"); ax.set_xlabel("Bujur"); ax.set_ylabel("Lintang")
ax.legend(handles=[Patch(color=ZC[z], label=f"Zona {z}") for z in ["Tinggi", "Sedang", "Rendah"]], loc="lower right", fontsize=8); plt.savefig(f"{OUT}/peta_zona.png", dpi=200, bbox_inches="tight"); plt.close()
k = kz.sort_values("IKW"); fig, ax = plt.subplots(figsize=(6.4, 4.4)); ax.barh(k.index, k.IKW, color=[ZC[z] for z in k.zona]); ax.set_xlabel("Indeks Kerawanan Wilayah (IKW)"); ax.grid(axis="x", alpha=.3)
plt.savefig(f"{OUT}/ikw.png", dpi=200, bbox_inches="tight"); plt.close()
bl = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]; fig, ax = plt.subplots(figsize=(6.4, 3.8))
for y, v in M["bulanan"].items(): ax.plot(bl, v, "-o", ms=3, label=y)
ax.set_yscale("log"); ax.set_ylabel("Jumlah hotspot (skala log)"); ax.legend(fontsize=8); ax.grid(alpha=.3); plt.savefig(f"{OUT}/bulanan.png", dpi=200, bbox_inches="tight"); plt.close()
print("selesai", sorted(__import__("os").listdir(OUT)))
