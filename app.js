"use strict";

const PALETTE = ["#1B4332", "#2D6A4F", "#52B788", "#D97706", "#0F766E", "#65A30D", "#B45309", "#1D4ED8"];

const state = {
  production: [],
  weather: [],
  soil: [],
  market: [],
  filters: {
    yrMin: 2015,
    yrMax: 2024,
    state: "ALL",
    crop: "ALL",
    season: "ALL",
    punjabFocus: false,
  },
  marketCommodity: "Wheat",
  explorerTable: "production",
  activeTab: "overview",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    const next = text[i + 1];
    if (inQuotes) {
      if (ch === '"' && next === '"') {
        cell += '"';
        i += 1;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        cell += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(cell);
      cell = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && next === "\n") i += 1;
      row.push(cell);
      if (row.length > 1 || row[0] !== "") rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += ch;
    }
  }
  if (cell !== "" || row.length > 0) {
    row.push(cell);
    rows.push(row);
  }
  if (rows.length === 0) return [];
  const headers = rows[0].map((h) => h.trim());
  const out = [];
  for (let r = 1; r < rows.length; r += 1) {
    const vals = rows[r];
    if (vals.length !== headers.length) continue;
    const obj = {};
    for (let c = 0; c < headers.length; c += 1) {
      obj[headers[c]] = vals[c].trim();
    }
    out.push(obj);
  }
  return out;
}

function toNum(v) {
  if (v === null || v === undefined || v === "" || v === "NaN" || v === "None") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function fmtNum(n, decimals = 0) {
  if (n === null || n === undefined || !Number.isFinite(n)) return "N/A";
  return n.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

function uniqueSorted(arr) {
  return Array.from(new Set(arr.filter((v) => v !== null && v !== undefined && v !== ""))).sort();
}

function pearsonCorrelation(xs, ys) {
  const n = xs.length;
  if (n < 3) return null;
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;
  let num = 0;
  let dx = 0;
  let dy = 0;
  for (let i = 0; i < n; i += 1) {
    const ax = xs[i] - mx;
    const ay = ys[i] - my;
    num += ax * ay;
    dx += ax * ax;
    dy += ay * ay;
  }
  if (dx === 0 || dy === 0) return null;
  return num / Math.sqrt(dx * dy);
}

function baseLayout(title, sourceNote) {
  return {
    title: { text: title, font: { size: 15, color: "#1B4332" } },
    template: "plotly_white",
    paper_bgcolor: "#FFFFFF",
    plot_bgcolor: "#F8FAF7",
    font: { color: "#1E293B", size: 12 },
    margin: { l: 58, r: 45, t: 54, b: 62 },
    legend: { orientation: "h", yanchor: "bottom", y: 1.02, xanchor: "right", x: 1 },
    annotations: [
      {
        text: `Source: ${sourceNote}`,
        xref: "paper",
        yref: "paper",
        x: 0,
        y: -0.2,
        showarrow: false,
        font: { size: 10, color: "#64748B" },
      },
    ],
  };
}

function renderEmptyChart(elId, msg = "No records match the active filters.") {
  if (!window.Plotly) return;
  window.Plotly.newPlot(
    elId,
    [],
    {
      paper_bgcolor: "#FFFFFF",
      plot_bgcolor: "#F8FAF7",
      xaxis: { visible: false },
      yaxis: { visible: false },
      annotations: [{ text: msg, xref: "paper", yref: "paper", x: 0.5, y: 0.5, showarrow: false, font: { size: 13, color: "#475569" } }],
      height: 340,
    },
    { responsive: true, displayModeBar: false }
  );
}

function renderKpis(containerId, cards) {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = cards
    .map(
      (c) => `
      <div class="kpi-card">
        <div class="kpi-label">${escapeHtml(c.label)}</div>
        <div class="kpi-value">${escapeHtml(c.value)}</div>
        <div class="kpi-note">${escapeHtml(c.note || "")}</div>
      </div>`
    )
    .join("");
}

function renderTable(containerId, columns, rows, maxRows = 120) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (rows.length === 0) {
    el.innerHTML = `<div style="padding:1rem; color:#475569; font-size:0.86rem;">No rows match the selected filters.</div>`;
    return;
  }
  const slice = rows.slice(0, maxRows);
  const thead = `<thead><tr>${columns.map((c) => `<th>${escapeHtml(c.label)}</th>`).join("")}</tr></thead>`;
  const tbody = `<tbody>${slice
    .map(
      (r) =>
        `<tr>${columns
          .map((c) => {
            const raw = c.render ? c.render(r[c.key], r) : r[c.key];
            return `<td>${escapeHtml(raw === null || raw === undefined || raw === "" ? "NULL" : raw)}</td>`;
          })
          .join("")}</tr>`
    )
    .join("")}</tbody>`;
  el.innerHTML = `<table>${thead}${tbody}</table>`;
}

function getFilteredData() {
  const { yrMin, yrMax, state: stFilter, crop, season } = state.filters;
  const prod = state.production.filter((r) => {
    if (r.year === null || r.year < yrMin || r.year > yrMax) return false;
    if (stFilter !== "ALL" && r.state_name !== stFilter) return false;
    if (crop !== "ALL" && r.crop_name !== crop) return false;
    if (season !== "ALL" && r.season !== season) return false;
    return true;
  });
  const weather = state.weather.filter((r) => {
    if (r.year === null || r.year < yrMin || r.year > yrMax) return false;
    if (stFilter !== "ALL" && r.state_name !== stFilter) return false;
    return true;
  });
  const soil = state.soil.filter((r) => {
    if (stFilter !== "ALL" && r.state_name !== stFilter) return false;
    if (r.sample_year !== null && (r.sample_year < yrMin || r.sample_year > yrMax)) return false;
    return true;
  });
  const market = state.market.filter((r) => {
    if (r.year !== null && (r.year < yrMin || r.year > yrMax)) return false;
    if (stFilter !== "ALL" && r.state_name !== stFilter) return false;
    return true;
  });
  return { prod, weather, soil, market };
}

function renderOverviewTab({ prod, weather, market }) {
  const totalProd = prod.reduce((s, r) => s + (r.production_tonnes || 0), 0);
  const totalArea = prod.reduce((s, r) => s + (r.area_hectares || 0), 0);
  const weightedYield = totalArea > 0 ? totalProd / totalArea : null;
  const years = uniqueSorted(prod.map((r) => r.year)).sort((a, b) => a - b);
  const statesCount = new Set(prod.map((r) => r.state_name)).size;
  const distCount = new Set(prod.map((r) => `${r.state_name}::${r.district_name}`)).size;
  const cropsCount = new Set(prod.map((r) => r.crop_name)).size;

  const byYearMap = new Map();
  prod.forEach((r) => {
    const entry = byYearMap.get(r.year) || { year: r.year, prod: 0, area: 0 };
    entry.prod += r.production_tonnes || 0;
    entry.area += r.area_hectares || 0;
    byYearMap.set(r.year, entry);
  });
  const annual = Array.from(byYearMap.values())
    .sort((a, b) => a.year - b.year)
    .map((e) => ({ ...e, yield: e.area > 0 ? e.prod / e.area : null }));

  let yoyStr = "N/A";
  let yoyNote = "Single year";
  if (annual.length >= 2) {
    const prev = annual[annual.length - 2];
    const curr = annual[annual.length - 1];
    if (prev.prod > 0) {
      const pct = ((curr.prod - prev.prod) / prev.prod) * 100;
      yoyStr = `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`;
    }
    yoyNote = `${prev.year} -> ${curr.year}`;
  }

  renderKpis("exec-kpis", [
    { label: "Total Production", value: `${fmtNum(totalProd / 1e6, 2)}M t`, note: `${fmtNum(totalProd, 0)} tonnes` },
    { label: "Cultivated Area", value: `${fmtNum(totalArea / 1e6, 2)}M ha`, note: `${fmtNum(totalArea, 0)} hectares` },
    { label: "Weighted Yield", value: weightedYield !== null ? `${weightedYield.toFixed(2)} t/ha` : "N/A", note: "Total Production / Area" },
    { label: "Latest YoY Change", value: yoyStr, note: yoyNote },
    { label: "Geographic Scope", value: `${statesCount} States`, note: `${distCount} districts | ${cropsCount} crops` },
  ]);

  const byCrop = new Map();
  const byState = new Map();
  prod.forEach((r) => {
    byCrop.set(r.crop_name, (byCrop.get(r.crop_name) || 0) + (r.production_tonnes || 0));
    byState.set(r.state_name, (byState.get(r.state_name) || 0) + (r.production_tonnes || 0));
  });
  const topCrops = Array.from(byCrop.entries()).sort((a, b) => b[1] - a[1]);
  const topStates = Array.from(byState.entries()).sort((a, b) => b[1] - a[1]);

  const obs = [];
  if (topCrops.length) obs.push(`Leading crop in active filter scope: <strong>${escapeHtml(topCrops[0][0])}</strong> (${fmtNum(topCrops[0][1], 0)} tonnes).`);
  if (topStates.length) obs.push(`Top producing state: <strong>${escapeHtml(topStates[0][0])}</strong> (${fmtNum(topStates[0][1] / 1e6, 2)}M tonnes).`);
  if (weather.length) obs.push(`Aligned weather coverage includes <strong>${fmtNum(weather.length)}</strong> monthly observations across ${new Set(weather.map((w) => w.district_name)).size} districts.`);
  if (market.length) obs.push(`Market benchmark tracks <strong>${fmtNum(market.length)}</strong> mandi price entries.`);
  document.getElementById("exec-observations").innerHTML = obs.map((o) => `<div class="info-box">${o}</div>`).join("");

  if (annual.length === 0) {
    renderEmptyChart("chart-annual-trend");
    renderEmptyChart("chart-top-crops");
    renderEmptyChart("chart-top-states");
  } else {
    window.Plotly.newPlot(
      "chart-annual-trend",
      [
        { x: annual.map((a) => a.year), y: annual.map((a) => a.prod), type: "bar", name: "Total Production (Tonnes)", marker: { color: "#2D6A4F" }, opacity: 0.85 },
        { x: annual.map((a) => a.year), y: annual.map((a) => a.yield), type: "scatter", mode: "lines+markers", name: "Weighted Yield (Tonnes/Ha)", yaxis: "y2", line: { color: "#D97706", width: 3 } },
      ],
      {
        ...baseLayout("Annual Crop Production & Yield Trend", "DES / data.gov.in Reference Benchmark"),
        xaxis: { title: "Year", dtick: 1 },
        yaxis: { title: "Production (Tonnes)" },
        yaxis2: { title: "Weighted Yield (t/ha)", overlaying: "y", side: "right" },
      },
      { responsive: true }
    );

    const cropSlice = topCrops.slice(0, 10).reverse();
    window.Plotly.newPlot(
      "chart-top-crops",
      [{ y: cropSlice.map((c) => c[0]), x: cropSlice.map((c) => c[1]), type: "bar", orientation: "h", marker: { color: "#2D6A4F" } }],
      { ...baseLayout("Top Crops by Total Production (Tonnes)", "AgriInsight Production"), xaxis: { title: "Production (Tonnes)" }, margin: { l: 120, r: 25, t: 54, b: 62 } },
      { responsive: true }
    );

    const stateSlice = topStates.slice(0, 10).reverse();
    window.Plotly.newPlot(
      "chart-top-states",
      [{ y: stateSlice.map((s) => s[0]), x: stateSlice.map((s) => s[1]), type: "bar", orientation: "h", marker: { color: "#1B4332" } }],
      { ...baseLayout("Top Producing States (Tonnes)", "AgriInsight Production"), xaxis: { title: "Production (Tonnes)" }, margin: { l: 120, r: 25, t: 54, b: 62 } },
      { responsive: true }
    );
  }

  // Punjab Case Study vs Rest-of-India Benchmark (filtered by year/crop/season only)
  const { yrMin, yrMax, crop, season } = state.filters;
  const benchSlice = state.production.filter((r) => {
    if (r.year === null || r.year < yrMin || r.year > yrMax) return false;
    if (crop !== "ALL" && r.crop_name !== crop) return false;
    if (season !== "ALL" && r.season !== season) return false;
    return true;
  });
  const pMap = new Map();
  const rMap = new Map();
  benchSlice.forEach((r) => {
    const target = r.state_name === "Punjab" ? pMap : rMap;
    const prev = target.get(r.crop_name) || { prod: 0, area: 0 };
    prev.prod += r.production_tonnes || 0;
    prev.area += r.area_hectares || 0;
    target.set(r.crop_name, prev);
  });
  const benchRows = [];
  pMap.forEach((pv, cName) => {
    const rv = rMap.get(cName);
    if (!rv || pv.area <= 0 || rv.area <= 0) return;
    const py = pv.prod / pv.area;
    const ry = rv.prod / rv.area;
    benchRows.push({
      crop_name: cName,
      punjab_yield: Number(py.toFixed(3)),
      rest_yield: Number(ry.toFixed(3)),
      diff_pct: Number((((py - ry) / ry) * 100).toFixed(2)),
    });
  });
  benchRows.sort((a, b) => b.punjab_yield - a.punjab_yield);
  if (benchRows.length === 0) {
    renderEmptyChart("chart-punjab-bench", "Select crops grown in both Punjab and peer states to view benchmark.");
  } else {
    window.Plotly.newPlot(
      "chart-punjab-bench",
      [
        { x: benchRows.map((b) => b.crop_name), y: benchRows.map((b) => b.punjab_yield), type: "bar", name: "Punjab Yield (t/ha)", marker: { color: "#1B4332" } },
        { x: benchRows.map((b) => b.crop_name), y: benchRows.map((b) => b.rest_yield), type: "bar", name: "Rest of India Avg (t/ha)", marker: { color: "#94A3B8" } },
      ],
      { ...baseLayout("Punjab Case Study vs Rest-of-India Weighted Yield", "DES Reference Benchmark"), barmode: "group", yaxis: { title: "Weighted Yield (t/ha)" } },
      { responsive: true }
    );
  }
  renderTable(
    "table-punjab-bench",
    [
      { key: "crop_name", label: "Crop" },
      { key: "punjab_yield", label: "Punjab Yield (t/ha)" },
      { key: "rest_yield", label: "Rest of India Yield (t/ha)" },
      { key: "diff_pct", label: "Yield Difference (%)", render: (v) => `${v >= 0 ? "+" : ""}${v}%` },
    ],
    benchRows
  );

  const cov = document.getElementById("footer-coverage");
  if (cov) cov.textContent = `Coverage: ${years[0] || yrMin}–${years[years.length - 1] || yrMax} | Filtered Production Rows: ${fmtNum(prod.length)}`;
}

function renderWeatherTab({ prod, weather }) {
  if (weather.length === 0) {
    renderKpis("weather-kpis", [{ label: "Weather Records", value: "0", note: "Adjust filters" }]);
    renderEmptyChart("chart-weather-trend");
    renderEmptyChart("chart-weather-anomaly");
    renderEmptyChart("chart-weather-scatter");
    return;
  }

  const distYearMap = new Map();
  let totalRain = 0;
  let tempSum = 0;
  let tempCount = 0;
  let missingTemp = 0;
  const distSet = new Set();
  const stateSet = new Set();

  weather.forEach((w) => {
    distSet.add(`${w.state_name}::${w.district_name}`);
    stateSet.add(w.state_name);
    totalRain += w.rainfall_mm || 0;
    if (w.temperature_c !== null) {
      tempSum += w.temperature_c;
      tempCount += 1;
    } else {
      missingTemp += 1;
    }
    const key = `${w.state_name}::${w.district_name}::${w.year}`;
    const entry = distYearMap.get(key) || { state: w.state_name, district: w.district_name, year: w.year, rain: 0, tempSum: 0, tempCnt: 0 };
    entry.rain += w.rainfall_mm || 0;
    if (w.temperature_c !== null) {
      entry.tempSum += w.temperature_c;
      entry.tempCnt += 1;
    }
    distYearMap.set(key, entry);
  });

  const yrMap = new Map();
  distYearMap.forEach((d) => {
    const yEntry = yrMap.get(d.year) || { year: d.year, rainSum: 0, dCount: 0, tempSum: 0, tCount: 0 };
    yEntry.rainSum += d.rain;
    yEntry.dCount += 1;
    if (d.tempCnt > 0) {
      yEntry.tempSum += d.tempSum / d.tempCnt;
      yEntry.tCount += 1;
    }
    yrMap.set(d.year, yEntry);
  });

  const annualW = Array.from(yrMap.values())
    .sort((a, b) => a.year - b.year)
    .map((y) => ({
      year: y.year,
      meanRain: y.rainSum / y.dCount,
      meanTemp: y.tCount > 0 ? y.tempSum / y.tCount : null,
    }));

  const meanAnnualRain = annualW.reduce((s, a) => s + a.meanRain, 0) / annualW.length;
  const meanTemp = tempCount > 0 ? tempSum / tempCount : null;

  renderKpis("weather-kpis", [
    { label: "Mean Annual District Rain", value: `${fmtNum(meanAnnualRain, 1)} mm`, note: "District-year average" },
    { label: "Station Aggregate Rain", value: `${fmtNum(totalRain, 0)} mm`, note: `${fmtNum(weather.length)} monthly rows` },
    { label: "Mean Observed Temp", value: meanTemp !== null ? `${meanTemp.toFixed(1)} °C` : "N/A", note: `Missing temp NULLs: ${missingTemp}` },
    { label: "Geographic Coverage", value: `${distSet.size} Districts`, note: `${stateSet.size} state(s)` },
  ]);

  window.Plotly.newPlot(
    "chart-weather-trend",
    [
      { x: annualW.map((a) => a.year), y: annualW.map((a) => a.meanRain), type: "bar", name: "Rainfall (mm)", marker: { color: "#0F766E" }, opacity: 0.85 },
      { x: annualW.map((a) => a.year), y: annualW.map((a) => a.meanTemp), type: "scatter", mode: "lines+markers", name: "Mean Temp (°C)", yaxis: "y2", line: { color: "#D97706", width: 3 } },
    ],
    {
      ...baseLayout("Annual Rainfall & Temperature Pattern", "IMD Reference Benchmark"),
      xaxis: { title: "Year", dtick: 1 },
      yaxis: { title: "Rainfall (mm)" },
      yaxis2: { title: "Temp (°C)", overlaying: "y", side: "right" },
    },
    { responsive: true }
  );

  const anomalies = annualW.map((a) => {
    const dep = meanAnnualRain > 0 ? ((a.meanRain - meanAnnualRain) / meanAnnualRain) * 100 : 0;
    let status = "Normal (-15% to +15%)";
    let color = "#2D6A4F";
    if (dep < -15) { status = "Deficit (<-15%)"; color = "#DC2626"; }
    else if (dep > 15) { status = "Excess (>+15%)"; color = "#0284C7"; }
    return { year: a.year, dep: Number(dep.toFixed(1)), status, color };
  });

  window.Plotly.newPlot(
    "chart-weather-anomaly",
    [{
      x: anomalies.map((a) => a.year),
      y: anomalies.map((a) => a.dep),
      type: "bar",
      marker: { color: anomalies.map((a) => a.color) },
      text: anomalies.map((a) => `${a.dep >= 0 ? "+" : ""}${a.dep}%`),
      textposition: "outside",
      name: "Departure %",
    }],
    {
      ...baseLayout("Annual Rainfall Departure (%) vs Baseline", "IMD Reference Benchmark"),
      xaxis: { title: "Year", dtick: 1 },
      yaxis: { title: "Departure (%)", zeroline: true },
      shapes: [
        { type: "line", x0: anomalies[0].year - 0.5, x1: anomalies[anomalies.length - 1].year + 0.5, y0: 15, y1: 15, line: { dash: "dot", color: "#0284C7", width: 1.5 } },
        { type: "line", x0: anomalies[0].year - 0.5, x1: anomalies[anomalies.length - 1].year + 0.5, y0: -15, y1: -15, line: { dash: "dot", color: "#DC2626", width: 1.5 } },
      ],
    },
    { responsive: true }
  );

  // Exploratory alignment (state, district, year)
  const prodKeyMap = new Map();
  prod.forEach((p) => {
    const k = `${p.state_name}::${p.district_name}::${p.year}`;
    const entry = prodKeyMap.get(k) || { prod: 0, area: 0 };
    entry.prod += p.production_tonnes || 0;
    entry.area += p.area_hectares || 0;
    prodKeyMap.set(k, entry);
  });
  const xs = [];
  const ys = [];
  const texts = [];
  distYearMap.forEach((w, k) => {
    const p = prodKeyMap.get(k);
    if (!p || p.area <= 0) return;
    xs.push(Number(w.rain.toFixed(1)));
    ys.push(Number((p.prod / p.area).toFixed(3)));
    texts.push(`${w.district}, ${w.state} (${w.year})`);
  });
  if (xs.length === 0) {
    renderEmptyChart("chart-weather-scatter", "No aligned district-year production and weather records.");
  } else {
    const r = pearsonCorrelation(xs, ys);
    const rLabel = r !== null ? `Pearson r = ${r.toFixed(3)} (n=${xs.length})` : `n=${xs.length}`;
    window.Plotly.newPlot(
      "chart-weather-scatter",
      [{ x: xs, y: ys, text: texts, mode: "markers", type: "scatter", name: rLabel, marker: { color: "#1B4332", size: 8, opacity: 0.72 } }],
      {
        ...baseLayout(`Exploratory Rainfall vs Weighted Yield (${rLabel})`, "Aligned Production & Weather"),
        xaxis: { title: "Annual District Rainfall (mm)" },
        yaxis: { title: "Weighted Yield (Tonnes/Ha)" },
      },
      { responsive: true }
    );
  }
}

function renderSoilTab({ soil }) {
  if (soil.length === 0) {
    renderKpis("soil-kpis", [{ label: "Soil Records", value: "0", note: "Adjust filters" }]);
    renderEmptyChart("chart-soil-ph");
    renderEmptyChart("chart-soil-npk");
    renderTable("table-soil-summary", [], []);
    return;
  }

  const allDistricts = new Set(state.production.map((p) => `${p.state_name}::${p.district_name}`)).size || 36;
  const coveredDistricts = new Set(soil.map((s) => `${s.state_name}::${s.district_name}`)).size;
  const covPct = (coveredDistricts / allDistricts) * 100;

  const phVals = soil.map((s) => s.soil_ph).filter((v) => v !== null);
  const nVals = soil.map((s) => s.nitrogen_value).filter((v) => v !== null);
  const pVals = soil.map((s) => s.phosphorus_value).filter((v) => v !== null);
  const kVals = soil.map((s) => s.potassium_value).filter((v) => v !== null);
  const missingN = soil.length - nVals.length;

  const avg = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null);

  renderKpis("soil-kpis", [
    { label: "District Coverage", value: `${covPct.toFixed(1)}%`, note: `${coveredDistricts} of ${allDistricts} districts` },
    { label: "Mean Soil pH", value: avg(phVals) !== null ? avg(phVals).toFixed(2) : "N/A", note: `${phVals.length} valid pH samples` },
    { label: "Mean Nitrogen (N)", value: avg(nVals) !== null ? `${avg(nVals).toFixed(1)} kg/ha` : "N/A", note: `Missing N preserved: ${missingN} rows` },
    { label: "Mean P / K", value: `${avg(pVals)?.toFixed(1) ?? "N/A"} / ${avg(kVals)?.toFixed(1) ?? "N/A"}`, note: "Unit: kg/ha" },
  ]);

  const phCounts = { "Acidic (< 6.5)": 0, "Neutral (6.5 - 7.5)": 0, "Alkaline (> 7.5)": 0 };
  phVals.forEach((v) => {
    if (v < 6.5) phCounts["Acidic (< 6.5)"] += 1;
    else if (v <= 7.5) phCounts["Neutral (6.5 - 7.5)"] += 1;
    else phCounts["Alkaline (> 7.5)"] += 1;
  });

  window.Plotly.newPlot(
    "chart-soil-ph",
    [{ x: Object.keys(phCounts), y: Object.values(phCounts), type: "bar", marker: { color: ["#D97706", "#2D6A4F", "#1B4332"] } }],
    { ...baseLayout("Soil Sample Distribution by pH Band", "ICAR Soil Health Benchmark"), yaxis: { title: "Sample Count" } },
    { responsive: true }
  );

  const classify = (vals, lowMax, medMax) => {
    const t = vals.length || 1;
    const low = vals.filter((v) => v < lowMax).length;
    const med = vals.filter((v) => v >= lowMax && v <= medMax).length;
    const high = vals.filter((v) => v > medMax).length;
    return { low: (low / t) * 100, med: (med / t) * 100, high: (high / t) * 100 };
  };
  const nBand = classify(nVals, 280, 560);
  const pBand = classify(pVals, 10, 25);
  const kBand = classify(kVals, 110, 280);
  const nutrients = ["Nitrogen (N)", "Phosphorus (P)", "Potassium (K)"];

  window.Plotly.newPlot(
    "chart-soil-npk",
    [
      { x: nutrients, y: [nBand.low, pBand.low, kBand.low].map((v) => Number(v.toFixed(1))), name: "Low", type: "bar", marker: { color: "#DC2626" } },
      { x: nutrients, y: [nBand.med, pBand.med, kBand.med].map((v) => Number(v.toFixed(1))), name: "Medium", type: "bar", marker: { color: "#D97706" } },
      { x: nutrients, y: [nBand.high, pBand.high, kBand.high].map((v) => Number(v.toFixed(1))), name: "High", type: "bar", marker: { color: "#2D6A4F" } },
    ],
    { ...baseLayout("N-P-K Adequacy Distribution (% Valid Samples)", "ICAR Reference Bands"), barmode: "stack", yaxis: { title: "Share (%)", range: [0, 105] } },
    { responsive: true }
  );

  const stMap = new Map();
  soil.forEach((s) => {
    const e = stMap.get(s.state_name) || { state_name: s.state_name, dists: new Set(), n: 0, ph: [], ni: [], phos: [], pot: [] };
    e.dists.add(s.district_name);
    e.n += 1;
    if (s.soil_ph !== null) e.ph.push(s.soil_ph);
    if (s.nitrogen_value !== null) e.ni.push(s.nitrogen_value);
    if (s.phosphorus_value !== null) e.phos.push(s.phosphorus_value);
    if (s.potassium_value !== null) e.pot.push(s.potassium_value);
    stMap.set(s.state_name, e);
  });
  const summaryRows = Array.from(stMap.values())
    .sort((a, b) => a.state_name.localeCompare(b.state_name))
    .map((e) => ({
      state_name: e.state_name,
      districts: e.dists.size,
      samples: e.n,
      mean_ph: avg(e.ph)?.toFixed(2) ?? "NULL",
      mean_n: avg(e.ni)?.toFixed(1) ?? "NULL",
      mean_p: avg(e.phos)?.toFixed(1) ?? "NULL",
      mean_k: avg(e.pot)?.toFixed(1) ?? "NULL",
    }));

  renderTable(
    "table-soil-summary",
    [
      { key: "state_name", label: "State" },
      { key: "districts", label: "Districts" },
      { key: "samples", label: "Samples" },
      { key: "mean_ph", label: "Mean pH" },
      { key: "mean_n", label: "Mean N (kg/ha)" },
      { key: "mean_p", label: "Mean P (kg/ha)" },
      { key: "mean_k", label: "Mean K (kg/ha)" },
    ],
    summaryRows
  );
}

function renderMarketTab({ market }) {
  const sel = document.getElementById("market-commodity");
  const commodities = uniqueSorted(market.map((m) => m.crop_name));
  if (sel && commodities.length > 0) {
    const prev = state.marketCommodity;
    sel.innerHTML = commodities.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
    state.marketCommodity = commodities.includes(prev) ? prev : commodities[0];
    sel.value = state.marketCommodity;
  }

  const rows = market.filter((m) => m.crop_name === state.marketCommodity);
  if (rows.length === 0) {
    renderKpis("market-kpis", [{ label: "Market Observations", value: "0", note: "Adjust filters" }]);
    renderEmptyChart("chart-market-band");
    renderEmptyChart("chart-market-seasonal");
    renderEmptyChart("chart-market-quadrant");
    return;
  }

  const modalVals = rows.map((r) => r.modal_price).filter((v) => v !== null);
  const minObs = Math.min(...rows.map((r) => r.min_price).filter((v) => v !== null));
  const maxObs = Math.max(...rows.map((r) => r.max_price).filter((v) => v !== null));
  const totalArr = rows.reduce((s, r) => s + (r.arrivals || 0), 0);
  const mandis = new Set(rows.map((r) => r.market_name)).size;
  const meanModal = modalVals.reduce((a, b) => a + b, 0) / modalVals.length;
  const dates = rows.map((r) => r.price_date).sort();

  renderKpis("market-kpis", [
    { label: "Mean Modal Price", value: `₹${fmtNum(meanModal, 2)}`, note: "INR/Quintal" },
    { label: "Observed Price Range", value: `₹${fmtNum(minObs, 0)} – ₹${fmtNum(maxObs, 0)}`, note: "Min to Max observed" },
    { label: "Total Arrivals", value: `${fmtNum(totalArr, 0)} t`, note: `Across ${mandis} mandi(s)` },
    { label: "Date Coverage", value: `${dates[0]} to ${dates[dates.length - 1]}`, note: `${fmtNum(rows.length)} entries` },
  ]);

  const monthMap = new Map();
  const calMonthMap = new Map();
  const mandiMap = new Map();

  rows.forEach((r) => {
    const ym = r.price_date.slice(0, 7);
    const me = monthMap.get(ym) || { ym, minSum: 0, modSum: 0, maxSum: 0, arr: 0, n: 0 };
    me.minSum += r.min_price || 0;
    me.modSum += r.modal_price || 0;
    me.maxSum += r.max_price || 0;
    me.arr += r.arrivals || 0;
    me.n += 1;
    monthMap.set(ym, me);

    const mNum = Number(r.price_date.slice(5, 7));
    if (r.modal_price !== null) {
      const ce = calMonthMap.get(mNum) || { mNum, sum: 0, n: 0 };
      ce.sum += r.modal_price;
      ce.n += 1;
      calMonthMap.set(mNum, ce);
    }

    const md = mandiMap.get(r.market_name) || { name: r.market_name, state: r.state_name, vals: [], arr: 0 };
    if (r.modal_price !== null) md.vals.push(r.modal_price);
    md.arr += r.arrivals || 0;
    mandiMap.set(r.market_name, md);
  });

  const mTrend = Array.from(monthMap.values())
    .sort((a, b) => a.ym.localeCompare(b.ym))
    .map((e) => ({ ym: e.ym, min: e.minSum / e.n, modal: e.modSum / e.n, max: e.maxSum / e.n, arr: e.arr }));

  window.Plotly.newPlot(
    "chart-market-band",
    [
      { x: mTrend.map((m) => m.ym), y: mTrend.map((m) => m.max), mode: "lines", line: { width: 0 }, showlegend: false, xaxis: "x", yaxis: "y" },
      { x: mTrend.map((m) => m.ym), y: mTrend.map((m) => m.min), mode: "lines", line: { width: 0 }, fill: "tonexty", fillcolor: "rgba(82,183,136,0.28)", name: "Min–Max Range", xaxis: "x", yaxis: "y" },
      { x: mTrend.map((m) => m.ym), y: mTrend.map((m) => m.modal), mode: "lines+markers", name: "Mean Modal Price", line: { color: "#1B4332", width: 2.4 }, xaxis: "x", yaxis: "y" },
      { x: mTrend.map((m) => m.ym), y: mTrend.map((m) => m.arr), type: "bar", name: "Arrivals (Tonnes)", marker: { color: "#D97706" }, opacity: 0.78, xaxis: "x", yaxis: "y2" },
    ],
    {
      ...baseLayout(`${state.marketCommodity} Modal Price Spread & Arrivals`, "AGMARKNET / CEDA Benchmark"),
      yaxis: { domain: [0.36, 1], title: "Price (INR/Quintal)" },
      yaxis2: { domain: [0, 0.28], title: "Arrivals (t)" },
      xaxis: { anchor: "y2", title: "Month" },
    },
    { responsive: true }
  );

  const mLabels = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const sIdx = Array.from(calMonthMap.values())
    .sort((a, b) => a.mNum - b.mNum)
    .map((c) => ({ label: mLabels[c.mNum], idx: Number((((c.sum / c.n) / meanModal) * 100).toFixed(2)) }));

  window.Plotly.newPlot(
    "chart-market-seasonal",
    [{ x: sIdx.map((s) => s.label), y: sIdx.map((s) => s.idx), mode: "lines+markers", line: { color: "#1B4332", width: 3 }, marker: { color: "#D97706", size: 8 }, name: "Seasonal Index" }],
    {
      ...baseLayout(`${state.marketCommodity} Month-of-Year Seasonal Price Index`, "AGMARKNET Benchmark"),
      yaxis: { title: "Index (100 = Mean)" },
      shapes: [{ type: "line", x0: 0, x1: sIdx.length - 1, y0: 100, y1: 100, line: { dash: "dash", color: "#64748B" } }],
    },
    { responsive: true }
  );

  const quad = Array.from(mandiMap.values())
    .filter((m) => m.vals.length >= 2)
    .map((m) => {
      const mean = m.vals.reduce((a, b) => a + b, 0) / m.vals.length;
      const variance = m.vals.reduce((s, v) => s + (v - mean) ** 2, 0) / (m.vals.length - 1);
      const cv = mean > 0 ? (Math.sqrt(variance) / mean) * 100 : 0;
      return { name: m.name, state: m.state, mean: Number(mean.toFixed(1)), cv: Number(cv.toFixed(2)), arr: m.arr };
    });

  if (quad.length === 0) {
    renderEmptyChart("chart-market-quadrant", "Not enough multi-month mandi records for volatility comparison.");
  } else {
    const maxArr = Math.max(...quad.map((q) => q.arr), 1);
    window.Plotly.newPlot(
      "chart-market-quadrant",
      [{
        x: quad.map((q) => q.mean),
        y: quad.map((q) => q.cv),
        text: quad.map((q) => `${q.name} (${q.state})<br>Arrivals: ${fmtNum(q.arr, 0)} t`),
        mode: "markers",
        type: "scatter",
        marker: {
          size: quad.map((q) => Math.max(10, Math.sqrt(q.arr / maxArr) * 34)),
          color: quad.map((_, i) => PALETTE[i % PALETTE.length]),
          opacity: 0.85,
        },
      }],
      {
        ...baseLayout(`${state.marketCommodity} Mandi Price vs Volatility (Bubble = Arrivals)`, "AGMARKNET Benchmark"),
        xaxis: { title: "Mean Modal Price (INR/Quintal)" },
        yaxis: { title: "Price Volatility CV (%)" },
      },
      { responsive: true }
    );
  }
}

function renderExplorerTab(filtered) {
  const tableRowsMap = {
    production: filtered.prod,
    weather: filtered.weather,
    soil: filtered.soil,
    market: filtered.market,
  };
  const rows = tableRowsMap[state.explorerTable] || [];
  const badge = document.getElementById("explorer-row-badge");
  if (badge) badge.textContent = `Showing top ${Math.min(120, rows.length)} of ${fmtNum(rows.length)} filtered rows`;

  if (rows.length === 0) {
    renderTable("explorer-table-wrap", [], []);
    return;
  }
  const cols = Object.keys(rows[0])
    .filter((k) => k !== "sample_year")
    .map((k) => ({ key: k, label: k }));
  renderTable("explorer-table-wrap", cols, rows, 120);
}

function downloadFilteredCsv() {
  const filtered = getFilteredData();
  const rows = { production: filtered.prod, weather: filtered.weather, soil: filtered.soil, market: filtered.market }[state.explorerTable] || [];
  if (rows.length === 0) return;
  const cols = Object.keys(rows[0]).filter((k) => k !== "sample_year");
  const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const csv = [cols.map(esc).join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `agriinsight_${state.explorerTable}_filtered.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

function renderAll() {
  const filtered = getFilteredData();
  renderOverviewTab(filtered);
  renderWeatherTab(filtered);
  renderSoilTab(filtered);
  renderMarketTab(filtered);
  renderExplorerTab(filtered);
}

function populateFilters() {
  const years = uniqueSorted(state.production.map((r) => r.year)).sort((a, b) => a - b);
  const states = uniqueSorted(state.production.map((r) => r.state_name));
  const crops = uniqueSorted(state.production.map((r) => r.crop_name));
  const seasons = uniqueSorted(state.production.map((r) => r.season));

  state.filters.yrMin = years[0] || 2015;
  state.filters.yrMax = years[years.length - 1] || 2024;

  const minSel = document.getElementById("filter-yr-min");
  const maxSel = document.getElementById("filter-yr-max");
  minSel.innerHTML = years.map((y) => `<option value="${y}">${y}</option>`).join("");
  maxSel.innerHTML = years.map((y) => `<option value="${y}">${y}</option>`).join("");
  minSel.value = String(state.filters.yrMin);
  maxSel.value = String(state.filters.yrMax);

  document.getElementById("filter-state").innerHTML =
    `<option value="ALL">All States (12)</option>` + states.map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("");
  document.getElementById("filter-crop").innerHTML =
    `<option value="ALL">All Crops (${crops.length})</option>` + crops.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  document.getElementById("filter-season").innerHTML =
    `<option value="ALL">All Seasons</option>` + seasons.map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("");
}

function wireEvents() {
  const punjabChk = document.getElementById("filter-punjab");
  const stateSel = document.getElementById("filter-state");
  const minSel = document.getElementById("filter-yr-min");
  const maxSel = document.getElementById("filter-yr-max");
  const cropSel = document.getElementById("filter-crop");
  const seasonSel = document.getElementById("filter-season");

  punjabChk.addEventListener("change", () => {
    state.filters.punjabFocus = punjabChk.checked;
    state.filters.state = punjabChk.checked ? "Punjab" : "ALL";
    stateSel.value = state.filters.state;
    renderAll();
  });

  stateSel.addEventListener("change", () => {
    state.filters.state = stateSel.value;
    punjabChk.checked = stateSel.value === "Punjab";
    renderAll();
  });

  minSel.addEventListener("change", () => {
    state.filters.yrMin = Number(minSel.value);
    if (state.filters.yrMin > state.filters.yrMax) {
      state.filters.yrMax = state.filters.yrMin;
      maxSel.value = String(state.filters.yrMax);
    }
    renderAll();
  });

  maxSel.addEventListener("change", () => {
    state.filters.yrMax = Number(maxSel.value);
    if (state.filters.yrMax < state.filters.yrMin) {
      state.filters.yrMin = state.filters.yrMax;
      minSel.value = String(state.filters.yrMin);
    }
    renderAll();
  });

  cropSel.addEventListener("change", () => { state.filters.crop = cropSel.value; renderAll(); });
  seasonSel.addEventListener("change", () => { state.filters.season = seasonSel.value; renderAll(); });

  document.getElementById("btn-reset-filters").addEventListener("click", () => {
    punjabChk.checked = false;
    stateSel.value = "ALL";
    cropSel.value = "ALL";
    seasonSel.value = "ALL";
    const years = uniqueSorted(state.production.map((r) => r.year)).sort((a, b) => a - b);
    state.filters = { yrMin: years[0] || 2015, yrMax: years[years.length - 1] || 2024, state: "ALL", crop: "ALL", season: "ALL", punjabFocus: false };
    minSel.value = String(state.filters.yrMin);
    maxSel.value = String(state.filters.yrMax);
    renderAll();
  });

  document.getElementById("market-commodity").addEventListener("change", (e) => {
    state.marketCommodity = e.target.value;
    renderMarketTab(getFilteredData());
  });

  document.getElementById("explorer-table-select").addEventListener("change", (e) => {
    state.explorerTable = e.target.value;
    renderExplorerTab(getFilteredData());
  });

  document.getElementById("btn-export-csv").addEventListener("click", downloadFilteredCsv);

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${state.activeTab}`));
      // Resize active Plotly charts cleanly after un-hiding tab
      setTimeout(() => {
        document.querySelectorAll(`#tab-${state.activeTab} .chart-box`).forEach((el) => {
          if (window.Plotly && el.data) window.Plotly.Plots.resize(el);
        });
      }, 40);
    });
  });
}

async function init() {
  const banner = document.getElementById("loading-banner");
  try {
    const [pText, wText, sText, mText] = await Promise.all([
      fetch("./data/processed/crop_production_clean.csv").then((r) => r.text()),
      fetch("./data/processed/weather_rainfall_clean.csv").then((r) => r.text()),
      fetch("./data/processed/soil_indicators_clean.csv").then((r) => r.text()),
      fetch("./data/processed/market_prices_clean.csv").then((r) => r.text()),
    ]);

    state.production = parseCsv(pText).map((r) => ({
      ...r,
      year: toNum(r.year),
      area_hectares: toNum(r.area_hectares),
      production_tonnes: toNum(r.production_tonnes),
      yield_value: toNum(r.yield_value),
    }));

    state.weather = parseCsv(wText).map((r) => ({
      ...r,
      year: toNum(r.year),
      rainfall_mm: toNum(r.rainfall_mm),
      temperature_c: toNum(r.temperature_c),
    }));

    state.soil = parseCsv(sText).map((r) => ({
      ...r,
      sample_year: toNum((r.sample_date || "").slice(0, 4)),
      soil_ph: toNum(r.soil_ph),
      nitrogen_value: toNum(r.nitrogen_value),
      phosphorus_value: toNum(r.phosphorus_value),
      potassium_value: toNum(r.potassium_value),
    }));

    state.market = parseCsv(mText).map((r) => ({
      ...r,
      year: toNum((r.price_date || "").slice(0, 4)),
      min_price: toNum(r.min_price),
      max_price: toNum(r.max_price),
      modal_price: toNum(r.modal_price),
      arrivals: toNum(r.arrivals),
    }));

    populateFilters();
    wireEvents();
    renderAll();
    if (banner) banner.style.display = "none";
  } catch (err) {
    if (banner) {
      banner.style.background = "#FEF2F2";
      banner.style.borderColor = "#EF4444";
      banner.style.color = "#991B1B";
      banner.textContent = `Could not load CSV datasets: ${err.message}`;
    }
  }
}

window.addEventListener("DOMContentLoaded", init);
