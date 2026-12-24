/* WebGIS Zona Rawan Karhutla Kalteng - logika aplikasi (vanilla JS, tanpa build step) */
(() => {
  const M = window.MODEL, GJ = window.KAB_GEOJSON, P = window.POINTS;
  const ZC = { Tinggi: "#d7301f", Sedang: "#f59e0b", Rendah: "#6b9e4f" };
  const CC = ["#e8622c", "#38bdf8", "#c084fc", "#facc15", "#34d399", "#f472b6"]; // warna per klaster
  const BULAN = ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"];
  const fmt = n => Number(n).toLocaleString("id-ID");
  const zonaOf = c => M.clusters[c].intensitas;
  const state = { year: "all", clusters: new Set(M.clusters.map(c => c.id)) };
  const $ = id => document.getElementById(id);
  Chart.defaults.color = "#a2968a"; Chart.defaults.borderColor = "#3a312a";
  Chart.defaults.font.family = "Archivo, sans-serif";

  $("periode").textContent = `${M.periode[0]} s.d. ${M.periode[1]}`;

  /* ---------- Tab ---------- */
  document.querySelectorAll(".tab").forEach(b => b.onclick = () => {
    document.querySelectorAll(".tab,.panel").forEach(e => e.classList.remove("active"));
    b.classList.add("active"); $(b.dataset.tab).classList.add("active");
    if (b.dataset.tab === "peta") setTimeout(() => map.invalidateSize(), 50);
  });

  /* ---------- Peta dasar ---------- */
  const map = L.map("map", { zoomControl: true }).setView([-1.6, 113.4], 7);
  const bases = {
    dark: L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", { attribution: "&copy; OpenStreetMap, CARTO" }),
    osm: L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap" }),
    sat: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { attribution: "Esri World Imagery" }),
  };
  let base = bases.dark.addTo(map);
  $("fBase").onchange = e => { map.removeLayer(base); base = bases[e.target.value].addTo(map); base.bringToBack(); };

  /* ---------- Layer zona per kabupaten (choropleth) ---------- */
  let selected = null;
  const styleKab = f => ({ color: "#f5efe8", weight: 1, fillColor: ZC[f.properties.zona] || "#555", fillOpacity: .45 });
  const zonaLayer = L.geoJSON(GJ, {
    style: styleKab,
    onEachFeature: (f, l) => {
      l.bindTooltip(`<b>${f.properties.nama}</b><br>Zona ${f.properties.zona} | IKW ${f.properties.ikw} | ${fmt(f.properties.total)} titik`, { sticky: true });
      l.on({
        mouseover: () => l.setStyle({ weight: 3, fillOpacity: .6 }),
        mouseout: () => { if (l !== selected) zonaLayer.resetStyle(l); },
        click: () => selectKab(l),
      });
    },
  }).addTo(map);
  const bounds = zonaLayer.getBounds();
  map.fitBounds(bounds);
  // Ukuran kontainer peta dapat berubah setelah CSS, font, atau tab selesai dimuat; sinkronkan ukuran dan tampilan awal.
  let userMoved = false;
  ["mousedown", "touchstart", "wheel"].forEach(ev => map.getContainer().addEventListener(ev, () => { userMoved = true; }, { passive: true }));
  const sesuaikan = () => { map.invalidateSize({ pan: false }); if (!userMoved) map.fitBounds(bounds); };
  if (window.ResizeObserver) new ResizeObserver(sesuaikan).observe($("map"));
  window.addEventListener("load", sesuaikan);
  $("btnReset").onclick = () => map.fitBounds(bounds);

  /* ---------- Heatmap & titik ---------- */
  const heat = L.heatLayer([], { radius: 12, blur: 16, maxZoom: 10, gradient: { .3: "#fde68a", .6: "#f97316", 1: "#b91c1c" } }).addTo(map);
  const ptsLayer = L.layerGroup();
  const renderer = L.canvas({ padding: .5 });
  function filtered() {
    return P.filter(p => (state.year === "all" || p[3] == state.year) && state.clusters.has(p[2]));
  }
  function refreshPoints() {
    const d = filtered();
    heat.setLatLngs(d.map(p => [p[0], p[1], Math.min(1, .3 + p[5] / 40)]));
    ptsLayer.clearLayers();
    d.forEach(p => L.circleMarker([p[0], p[1]], { renderer, radius: 2.5, weight: 0, fillOpacity: .8, fillColor: CC[p[2]] })
      .bindPopup(`Klaster ${p[2]} (intensitas ${zonaOf(p[2])})<br>FRP ${p[5]} MW<br>${BULAN[p[4]-1]} ${p[3]}`).addTo(ptsLayer));
  }

  /* ---------- Centroid klaster ---------- */
  const centLayer = L.layerGroup(M.clusters.map(c => L.marker([c.lat, c.lon], {
    icon: L.divIcon({ className: "", iconSize: [30, 30], html:
      `<div style="width:30px;height:30px;border-radius:50%;background:${CC[c.id]};border:3px solid #fff;display:grid;place-items:center;color:#111;font:800 13px Archivo">${c.id}</div>` }),
  }).bindPopup(`<b>Centroid klaster ${c.id}</b><br>Intensitas ${c.intensitas}<br>${fmt(c.jumlah)} titik<br>Brightness rata-rata ${c.brightness} K<br>FRP rata-rata ${c.frp} MW`))).addTo(map);

  const toggle = (id, layer) => $(id).onchange = e => e.target.checked ? layer.addTo(map) : map.removeLayer(layer);
  toggle("lyrZona", zonaLayer); toggle("lyrHeat", heat); toggle("lyrPts", ptsLayer); toggle("lyrCent", centLayer);

  /* ---------- Filter ---------- */
  $("fYear").innerHTML = `<option value="all">Semua tahun</option>` + Object.keys(M.bulanan).map(y => `<option>${y}</option>`).join("");
  $("fYear").onchange = e => { state.year = e.target.value; refreshPoints(); };
  $("fCluster").innerHTML = M.clusters.map(c => `<label class="row"><input type="checkbox" value="${c.id}" checked>
    <i style="width:10px;height:10px;border-radius:50%;background:${CC[c.id]}"></i>Klaster ${c.id} <span class="text-dim">(intensitas ${c.intensitas})</span></label>`).join("");
  $("fCluster").onchange = e => { const v = +e.target.value; e.target.checked ? state.clusters.add(v) : state.clusters.delete(v); refreshPoints(); };
  $("kabList").innerHTML = GJ.features.map(f => `<option value="${f.properties.nama}">`).join("");
  $("fSearch").onchange = e => {
    const q = e.target.value.toLowerCase();
    zonaLayer.eachLayer(l => { if (l.feature.properties.nama.toLowerCase() === q) selectKab(l); });
  };
  $("legend").innerHTML = `<div style="font-family:Archivo;font-weight:600;margin-bottom:4px">Zona rawan (IKW)</div>` +
    ["Tinggi","Sedang","Rendah"].map(z => `<div><i style="background:${ZC[z]}"></i>${z}</div>`).join("");

  /* ---------- Panel detail kabupaten ---------- */
  let kabChart;
  const REKOM = { // zona relatif; rekomendasi bersifat indikatif dan perlu validasi pemangku kepentingan
    Tinggi: "Prioritaskan patroli terpadu harian dan penempatan menara pengawas pada musim kemarau.",
    Sedang: "Patroli berkala dan kesiapsiagaan regu pemadam pada bulan puncak hotspot.",
    Rendah: "Pemantauan rutin berbasis citra satelit dan sosialisasi pencegahan pembakaran lahan.",
  };
  function selectKab(l) {
    if (selected) zonaLayer.resetStyle(selected);
    selected = l; l.setStyle({ weight: 3, color: "#fff", fillOpacity: .65 });
    map.fitBounds(l.getBounds(), { padding: [30, 30] });
    const p = l.feature.properties;
    if (window.innerWidth < 1024) setTimeout(() => $("detail").scrollIntoView({ behavior: "smooth", block: "start" }), 350);
    $("detailEmpty").classList.add("hidden");
    const b = $("detailBody"); b.classList.remove("hidden");
    b.innerHTML = `
      <div><h3 class="font-display text-xl font-extrabold">${p.nama}</h3>
        <span class="badge" style="background:${ZC[p.zona]}">Zona ${p.zona}</span>
        <span class="text-dim text-sm ml-1">relatif antar kabupaten/kota, klaster dominan ${p.klaster_dominan}</span></div>
      <div class="grid grid-cols-2 gap-3 text-sm">
        <div class="card kpi p-3"><b>${fmt(p.total)}</b><span>titik panas</span></div>
        <div class="card kpi p-3"><b>${fmt(Math.round(p.frp_total))}</b><span>total FRP (MW)</span></div>
        <div class="card kpi p-3"><b>${fmt(p.kepadatan)}</b><span>titik per 1.000 km2</span></div>
        <div class="card kpi p-3"><b>${p.pct_intensitas_tinggi}%</b><span>titik intensitas tinggi</span></div>
        <div class="card kpi p-3"><b>${p.ikw}</b><span>Indeks Kerawanan (IKW)</span></div>
        <div class="card kpi p-3"><b>${p.brightness_mean} K</b><span>rata-rata brightness</span></div>
      </div>
      <div><h4 class="h2"><i data-lucide="activity"></i>Tren tahunan</h4><canvas id="cKab" height="150"></canvas></div>
      <div><h4 class="h2"><i data-lucide="chart-pie"></i>Komposisi klaster</h4>
        ${p.per_klaster.map((n, i) => `<div class="text-sm flex items-center gap-2 mb-1"><span style="width:70px">Klaster ${i}</span>
          <div style="flex:1;background:#2a231d;height:8px;border-radius:4px"><div style="width:${n / p.total * 100}%;background:${CC[i]};height:8px;border-radius:4px"></div></div>
          <span class="text-dim" style="width:42px;text-align:right">${(n / p.total * 100).toFixed(1)}%</span></div>`).join("")}</div>
      <div class="card p-3 text-sm flex gap-2"><i data-lucide="shield-alert" class="text-ember shrink-0"></i>${REKOM[p.zona]}</div>`;
    lucide.createIcons();
    kabChart?.destroy();
    kabChart = new Chart($("cKab"), { type: "bar", data: { labels: Object.keys(p.per_tahun),
      datasets: [{ data: Object.values(p.per_tahun), backgroundColor: ZC[p.zona] }] },
      options: { plugins: { legend: { display: false } }, scales: { y: { type: "logarithmic" } } } });
  }

  /* ---------- Analisis K-Means ---------- */
  const tahap = ["Pengumpulan data","Pra-pemrosesan data","Penentuan jumlah klaster","Pemodelan K-Means","Evaluasi klaster","Penentuan zona rawan","Implementasi WebGIS"];
  $("tahapan").innerHTML = tahap.map((t, i) => `<div><small>Tahap ${i + 1}</small>${t}</div>`).join("");
  const kpi = [[M.k_opt, "klaster optimal (Elbow)"], [M.silhouette, "Silhouette Score"], [M.dbi, "Davies-Bouldin Index"], [fmt(M.funnel.at(-1).n), "titik dimodelkan"]];
  $("kpi").innerHTML = kpi.map(([v, l]) => `<div class="card kpi"><b>${v}</b><span>${l}</span></div>`).join("");

  new Chart($("cElbow"), { type: "line", data: { labels: M.sse.map((_, i) => i + 1), datasets: [{ data: M.sse, borderColor: "#e8622c", tension: .25,
    pointRadius: M.sse.map((_, i) => i + 1 === M.k_opt ? 8 : 3), pointBackgroundColor: M.sse.map((_, i) => i + 1 === M.k_opt ? "#fff" : "#e8622c") }] },
    options: { plugins: { legend: { display: false } }, scales: { x: { title: { display: true, text: "k" } }, y: { title: { display: true, text: "SSE" } } } } });
  new Chart($("cCluster"), { type: "doughnut", data: { labels: M.clusters.map(c => `Klaster ${c.id} (${c.intensitas})`),
    datasets: [{ data: M.clusters.map(c => c.jumlah), backgroundColor: M.clusters.map(c => CC[c.id]), borderColor: "#1f1a16" }] },
    options: { plugins: { legend: { position: "right" } } } });
  new Chart($("cFunnel"), { type: "bar", data: { labels: M.funnel.map(f => f.tahap), datasets: [{ data: M.funnel.map(f => f.n), backgroundColor: "#e8622c" }] },
    options: { indexAxis: "y", plugins: { legend: { display: false } } } });
  new Chart($("cMonth"), { type: "line", data: { labels: BULAN, datasets: Object.entries(M.bulanan).map(([y, v], i) =>
    ({ label: y, data: v, borderColor: CC[i % CC.length], tension: .3, pointRadius: 2 })) }, options: { scales: { y: { type: "logarithmic" } } } });

  if (M.per_k) new Chart($("cSilK"), { type: "line", data: { labels: M.per_k.map(d => d.k), datasets: [
    { label: "Silhouette", data: M.per_k.map(d => d.silhouette), borderColor: "#34d399", yAxisID: "y" },
    { label: "Davies-Bouldin", data: M.per_k.map(d => d.dbi), borderColor: "#e8622c", yAxisID: "y1" }] },
    options: { scales: { x: { title: { display: true, text: "k" } }, y: { position: "left" }, y1: { position: "right", grid: { drawOnChartArea: false } } } } });
  $("tCluster").innerHTML = `<tr><th>Klaster</th><th>Intensitas</th><th>Jumlah</th><th>Lat</th><th>Lon</th><th>Brightness (K)</th><th>FRP (MW)</th><th>Severitas</th></tr>` +
    M.clusters.map(c => `<tr><td>${c.id}</td><td><span class="badge" style="background:${ZC[c.intensitas]}">${c.intensitas}</span></td><td>${fmt(c.jumlah)}</td>
      <td>${c.lat}</td><td>${c.lon}</td><td>${c.brightness}</td><td>${c.frp}</td><td>${c.severitas}</td></tr>`).join("");

  /* ---------- Tabel kabupaten (sortable) + CSV ---------- */
  const rows = GJ.features.map(f => f.properties);
  const cols = [["nama","Kabupaten/Kota"],["zona","Zona"],["ikw","IKW"],["total","Total hotspot"],["kepadatan","Titik per 1.000 km2"],["pct_intensitas_tinggi","% intensitas tinggi"],["klaster_dominan","Klaster dominan"],["frp_total","Total FRP (MW)"],["brightness_mean","Brightness rata-rata"]];
  let sortKey = "total", asc = false;
  function renderKab() {
    rows.sort((a, b) => (a[sortKey] > b[sortKey] ? 1 : -1) * (asc ? 1 : -1));
    $("tKab").innerHTML = `<tr>${cols.map(([k, t]) => `<th data-k="${k}">${t}</th>`).join("")}</tr>` + rows.map(r => `<tr>
      <td>${r.nama}</td><td><span class="badge" style="background:${ZC[r.zona]}">${r.zona}</span></td><td>${r.ikw}</td>
      <td>${fmt(r.total)}</td><td>${fmt(r.kepadatan)}</td><td>${r.pct_intensitas_tinggi}</td><td>${r.klaster_dominan}</td><td>${fmt(r.frp_total)}</td><td>${r.brightness_mean}</td></tr>`).join("");
    $("tKab").querySelectorAll("th").forEach(th => th.onclick = () => { asc = sortKey === th.dataset.k ? !asc : false; sortKey = th.dataset.k; renderKab(); });
  }
  renderKab();
  $("btnCsv").onclick = () => {
    const csv = [cols.map(c => c[0]).join(",")].concat(rows.map(r => cols.map(c => `"${r[c[0]]}"`).join(","))).join("\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = "profil_zona_kabupaten.csv"; a.click();
  };

  refreshPoints();
  lucide.createIcons();
})();
