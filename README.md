# WebGIS Zona Rawan Karhutla Kalimantan Tengah

Implementasi Tahap 6 (WebGIS) dari skripsi *Pemetaan Zona Rawan Karhutla di Kalimantan Tengah Menggunakan Algoritma K-Means Berbasis WebGIS*. Aplikasi sepenuhnya client-side (Leaflet.js, Leaflet.heat, Chart.js, Tailwind CSS, Lucide Icons) sehingga bisa di-hosting gratis di GitHub Pages.

## Struktur
```
index.html            halaman utama (3 tab: Peta, Analisis KDD, Profil Wilayah)
css/style.css         tema dan tata letak
js/app.js             logika peta, filter, grafik, tabel
data/kabupaten.js     poligon 14 kab/kota (GADM, disederhanakan) + profil zona
data/model.js         hasil Elbow, K-Means, Silhouette, DBI, funnel pra-pemrosesan
data/points.js        sampel 20.000 titik hotspot untuk heatmap dan layer titik
scripts/build_data.py pipeline KDD Tahap 1-5 untuk membangun ulang folder data/
```

## Deploy ke GitHub Pages
1. Buat repository baru, unggah seluruh isi folder ini ke branch `main`.
2. Settings > Pages > Source: *Deploy from a branch*, pilih `main` dan folder `/ (root)`.
3. Tunggu 1-2 menit, situs aktif di `https://<username>.github.io/<nama-repo>/`.

## Memperbarui data
```
pip install pandas numpy scikit-learn shapely
python scripts/build_data.py --csv hotspot_kalteng_clean_2022_2026.csv --gadm gadm41_IDN_2.json
```
File CSV dan GADM mentah tidak perlu di-commit (ukurannya besar); cukup folder `data/` hasil build.
