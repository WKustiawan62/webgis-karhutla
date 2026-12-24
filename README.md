# WebGIS Zona Rawan Karhutla Kalimantan Tengah

Implementasi tahap WebGIS dari penelitian *Pemetaan Zona Rawan Karhutla di Kalimantan Tengah Menggunakan Algoritma K-Means Berbasis WebGIS*. Aplikasi sepenuhnya client-side (Leaflet, Leaflet.heat, Chart.js, Tailwind CSS, Lucide Icons) sehingga dapat di-hosting gratis di GitHub Pages.

## Definisi zona rawan
1. **Klaster** (K-Means, k = 4, fitur latitude, longitude, brightness, FRP) diberi **kelas intensitas** Rendah atau Tinggi berdasarkan selisih severitas terbesar.
2. **Zona rawan per kabupaten/kota** ditentukan oleh **Indeks Kerawanan Wilayah (IKW)** = 0,5 x peringkat persentil kepadatan hotspot (titik per 1.000 km2) + 0,5 x proporsi titik pada klaster intensitas tinggi. Zona bersifat relatif (tersil) antar 14 kabupaten/kota.

## Struktur
```
index.html             3 tab: Peta, Analisis K-Means, Profil Wilayah
css/ js/               tema dan logika aplikasi (css/tw.css = utilitas Tailwind 3.4.17 yang sudah dikompilasi, tanpa CDN)
data/                  kabupaten.js, model.js, points.js (dibuat oleh build_data.py)
scripts/build_data.py  pipeline K-Means (pra-pemrosesan sampai evaluasi) untuk membangun folder data/
scripts/evaluasi_tambahan.py   Silhouette/DBI per k, kestabilan, ablasi, sensitivitas NRT dan bobot IKW
scripts/buat_gambar.py         gambar untuk laporan
scripts/gambar_tambahan.py     gambar sebaran titik panas dan tahapan K-Means
scripts/validasi_eksternal.py  korelasi dengan luas kebakaran SiPongi+ (periode sepadan, tanpa 2023)
scripts/uji_gambut.py          persentase gambut per kabupaten dan perbandingan titik gambut vs non-gambut
hasil/                 evaluasi.json, validasi_eksternal.json, gambar, data_sipongi/
notebook/              notebook Colab v2 (sudah dieksekusi)
```

## Deploy ke GitHub Pages
Unggah **isi** folder ini (bukan folder induknya) ke root repository, lalu Settings > Pages > Deploy from a branch > `main` / `(root)`.

## Membangun ulang data
```
pip install pandas numpy scikit-learn shapely pyproj scipy matplotlib
python scripts/evaluasi_tambahan.py --csv hotspot_kalteng_clean_2022_2026.csv --gadm gadm41_IDN_2.json --out hasil
python scripts/build_data.py --csv hotspot_kalteng_clean_2022_2026.csv --gadm gadm41_IDN_2.json
```

## Catatan data
Periode data 1 Januari 2022 sampai 9 Desember 2026. Data Archive (standard processing) berakhir 31 Agustus 2026; data 1 September 2026 dan sesudahnya berstatus NRT yang bersifat sementara. Ganti dengan standard processing saat tersedia, lalu jalankan ulang skrip.

## Data yang tidak disertakan
Raster gambut (`10N_110E.tif`, `00N_110E.tif`) tidak disertakan karena sumber dan lisensinya perlu dicatat sendiri. Jalankan `uji_gambut.py` dengan opsi `--tif` yang menunjuk ke kedua berkas tersebut.
