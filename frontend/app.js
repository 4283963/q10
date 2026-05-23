const API_BASE = window.location.origin;

const state = {
  priceChart: null,
  candlestickSeries: null,
  maSeries: {},
  macdChart: null,
  macdHistogram: null,
  macdDif: null,
  macdDea: null,
  navChart: null,
  navSeriesA: null,
  navSeriesB: null,
  _syncRaf: 0,
  _lastRange: null,
  _resizeRaf: 0,
  _batchSetRaf: 0,
  _compareMode: false,
};

function $(id) {
  return document.getElementById(id);
}

function setStatus(text, isError = false) {
  const el = $("status");
  el.textContent = text || "";
  el.classList.toggle("error", !!isError);
}

function toUnix(iso) {
  if (!iso) return 0;
  const d = new Date(iso);
  return Math.floor(d.getTime() / 1000);
}

async function loadSymbols() {
  try {
    const res = await fetch(`${API_BASE}/api/symbols`);
    const data = await res.json();
    const sel = $("symbol");
    sel.innerHTML = "";
    (data.symbols || []).forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s;
      opt.textContent = s;
      sel.appendChild(opt);
    });
  } catch (e) {
    console.error(e);
  }
}

function initCharts() {
  const baseChartOpts = {
    layout: { background: { type: "solid", color: "#0f1419" }, textColor: "#c7d2dc" },
    grid: { vertLines: { color: "#1e2633" }, horzLines: { color: "#1e2633" } },
    rightPriceScale: { borderColor: "#2a3340" },
    timeScale: {
      borderColor: "#2a3340",
      timeVisible: true,
      secondsVisible: false,
      rightOffset: 8,
      barSpacing: 6,
      minBarSpacing: 1,
    },
    localization: {
      priceFormatter: (p) => (p === undefined || p === null ? "-" : p.toFixed(4)),
    },
    crosshair: {
      mode: LightweightCharts.CrosshairMode.Normal,
      vertLine: { labelBackgroundColor: "#3f83c8" },
      horzLine: { labelBackgroundColor: "#3f83c8" },
    },
  };

  const priceEl = $("priceChart");
  state.priceChart = LightweightCharts.createChart(priceEl, {
    ...baseChartOpts,
    crosshair: { ...baseChartOpts.crosshair },
  });

  state.candlestickSeries = state.priceChart.addCandlestickSeries({
    upColor: "#26a69a",
    downColor: "#ef5350",
    wickUpColor: "#26a69a",
    wickDownColor: "#ef5350",
    borderVisible: false,
  });

  state.maSeries.maFast = state.priceChart.addLineSeries({
    color: "#ffb74d",
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
  });
  state.maSeries.maSlow = state.priceChart.addLineSeries({
    color: "#64b5f6",
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
  });

  const macdEl = $("macdChart");
  state.macdChart = LightweightCharts.createChart(macdEl, {
    ...baseChartOpts,
    rightPriceScale: { borderColor: "#2a3340" },
    crosshair: {
      ...baseChartOpts.crosshair,
      horzLine: { visible: false, labelVisible: false },
    },
  });
  state.macdDif = state.macdChart.addLineSeries({
    color: "#ffb74d", lineWidth: 1,
    priceLineVisible: false, lastValueVisible: false,
  });
  state.macdDea = state.macdChart.addLineSeries({
    color: "#64b5f6", lineWidth: 1,
    priceLineVisible: false, lastValueVisible: false,
  });
  state.macdHistogram = state.macdChart.addHistogramSeries({
    priceFormat: { type: "volume" },
    priceScaleId: "",
  });
  state.macdHistogram.priceScale().applyOptions({ scaleMargins: { top: 0.1, bottom: 0 } });

  const navEl = $("navChart");
  state.navChart = LightweightCharts.createChart(navEl, {
    ...baseChartOpts,
    crosshair: {
      ...baseChartOpts.crosshair,
      horzLine: { labelBackgroundColor: "#3f83c8" },
    },
  });
  state.navSeriesA = state.navChart.addLineSeries({
    color: "#7cc4ff",
    lineWidth: 2,
    title: "策略 A",
    priceLineVisible: true,
    lastValueVisible: true,
  });
  state.navSeriesB = state.navChart.addLineSeries({
    color: "#ffab91",
    lineWidth: 2,
    title: "策略 B",
    priceLineVisible: true,
    lastValueVisible: true,
    visible: false,
  });

  syncTimeScales();
  handleResize();
}

function syncTimeScales() {
  const charts = [state.priceChart, state.macdChart, state.navChart];
  let syncSource = -1;

  charts.forEach((c, idx) => {
    c.timeScale().subscribeVisibleLogicalRangeChange((range) => {
      if (syncSource === idx || !range) return;
      if (state._syncRaf) return;
      syncSource = idx;
      state._syncRaf = requestAnimationFrame(() => {
        const r = charts[idx].timeScale().getVisibleLogicalRange();
        if (r) {
          charts.forEach((other, i) => {
            if (i !== idx) other.timeScale().setVisibleLogicalRange(r);
          });
        }
        state._syncRaf = 0;
        syncSource = -1;
      });
    });
  });
}

function handleResize() {
  const resize = () => {
    if (state._resizeRaf) cancelAnimationFrame(state._resizeRaf);
    state._resizeRaf = requestAnimationFrame(() => {
      state._resizeRaf = 0;
      [
        [state.priceChart, "priceChart"],
        [state.macdChart, "macdChart"],
        [state.navChart, "navChart"],
      ].forEach(([chart, id]) => {
        if (!chart) return;
        const el = $(id);
        chart.applyOptions({ width: el.clientWidth, height: el.clientHeight });
      });
    });
  };
  window.addEventListener("resize", resize, { passive: true });
  resize();
}

function buildBasePayload() {
  return {
    symbol: $("symbol").value,
    start: $("startTime").value || null,
    end: $("endTime").value || null,
    initial_capital: parseFloat($("initialCapital").value) || 100000,
    commission_bps: parseFloat($("commissionBps").value) || 0,
    bar_seconds: parseInt($("barSeconds").value) || 60,
    seed: parseInt($("seed").value) || null,
    slippage: {
      latency_ms: parseInt($("latencyMs").value) || 0,
      latency_jitter_ms: parseInt($("latencyJitter").value) || 0,
      slippage_bps: parseFloat($("slippageBps").value) || 0,
      slippage_jitter_bps: parseFloat($("slippageJitter").value) || 0,
    },
  };
}

function buildStrategyConfig(suffix) {
  return {
    ma: {
      fast: parseInt($(`maFast_${suffix}`).value) || 5,
      slow: parseInt($(`maSlow_${suffix}`).value) || 20,
    },
    macd: {
      fast: parseInt($(`macdFast_${suffix}`).value) || 12,
      slow: parseInt($(`macdSlow_${suffix}`).value) || 26,
      signal: parseInt($(`macdSignal_${suffix}`).value) || 9,
    },
    strategy: {
      use_ma: $(`useMA_${suffix}`).checked,
      use_macd: $(`useMACD_${suffix}`).checked,
    },
  };
}

function buildChartArrays(rows, fastKey, slowKey) {
  const candles = new Array(rows.length);
  const maFast = new Array(rows.length);
  const maSlow = new Array(rows.length);
  const navData = new Array(rows.length);
  const difData = new Array(rows.length);
  const deaData = new Array(rows.length);
  const histData = new Array(rows.length);

  let cLen = 0, fLen = 0, sLen = 0, nLen = 0, dLen = 0, deLen = 0, hLen = 0;

  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    const t = toUnix(r.timestamp);
    if (!t) continue;
    if (r.open != null && r.high != null && r.low != null && r.close != null) {
      candles[cLen++] = { time: t, open: r.open, high: r.high, low: r.low, close: r.close };
    }
    if (r[fastKey] != null && !Number.isNaN(r[fastKey])) {
      maFast[fLen++] = { time: t, value: r[fastKey] };
    }
    if (r[slowKey] != null && !Number.isNaN(r[slowKey])) {
      maSlow[sLen++] = { time: t, value: r[slowKey] };
    }
    if (r.nav != null && !Number.isNaN(r.nav)) {
      navData[nLen++] = { time: t, value: r.nav };
    }
    if (r.dif != null && !Number.isNaN(r.dif)) {
      difData[dLen++] = { time: t, value: r.dif };
    }
    if (r.dea != null && !Number.isNaN(r.dea)) {
      deaData[deLen++] = { time: t, value: r.dea };
    }
    if (r.macd != null && !Number.isNaN(r.macd)) {
      histData[hLen++] = {
        time: t,
        value: r.macd,
        color: r.macd >= 0 ? "#26a69a" : "#ef5350",
      };
    }
  }

  candles.length = cLen;
  maFast.length = fLen;
  maSlow.length = sLen;
  navData.length = nLen;
  difData.length = dLen;
  deaData.length = deLen;
  histData.length = hLen;

  return { candles, maFast, maSlow, navData, difData, deaData, histData };
}

function buildMarkers(buy_signals, sell_signals) {
  const markers = [];
  (buy_signals || []).forEach((s) => {
    markers.push({
      time: toUnix(s.time),
      position: "belowBar",
      color: "#26a69a",
      shape: "arrowUp",
      text: `B ${s.price.toFixed(2)}`,
    });
  });
  (sell_signals || []).forEach((s) => {
    markers.push({
      time: toUnix(s.time),
      position: "aboveBar",
      color: "#ef5350",
      shape: "arrowDown",
      text: `S ${s.price.toFixed(2)}`,
    });
  });
  markers.sort((a, b) => a.time - b.time);
  return markers;
}

function renderSingleResult(result) {
  const { kline, metrics, buy_signals, sell_signals } = result;
  const rows = kline.data || [];

  const fastKey = `ma${result.ma_fast}`;
  const slowKey = `ma${result.ma_slow}`;
  const built = buildChartArrays(rows, fastKey, slowKey);
  const markers = buildMarkers(buy_signals, sell_signals);

  if (state._batchSetRaf) cancelAnimationFrame(state._batchSetRaf);
  state._batchSetRaf = requestAnimationFrame(() => {
    state._batchSetRaf = 0;

    state.candlestickSeries.setData(built.candles);
    state.maSeries.maFast.setData(built.maFast);
    state.maSeries.maSlow.setData(built.maSlow);
    state.macdDif.setData(built.difData);
    state.macdDea.setData(built.deaData);
    state.macdHistogram.setData(built.histData);

    state.navSeriesA.setData(built.navData);
    state.navSeriesA.applyOptions({ title: "策略 A", visible: true });
    state.navSeriesB.setData([]);
    state.navSeriesB.applyOptions({ visible: false });

    if (state.candlestickSeries.setMarkers) {
      state.candlestickSeries.setMarkers(markers);
    }

    if (built.candles.length) {
      state.priceChart.timeScale().fitContent();
      state.macdChart.timeScale().fitContent();
      state.navChart.timeScale().fitContent();
    }

    renderSingleMetrics(metrics);
    $("chartTag").textContent = "（策略 A）";
    $("chartTag").style.color = "#7cc4ff";
  });
}

function renderCompareResult(data) {
  const resA = data.strategy_a;
  const resB = data.strategy_b;

  if (!resA && !resB) return;
  const primary = resA || resB;
  const primaryLabel = resA ? "A" : "B";

  const rows = primary.kline.data || [];
  const fastKey = `ma${primary.ma_fast}`;
  const slowKey = `ma${primary.ma_slow}`;
  const built = buildChartArrays(rows, fastKey, slowKey);
  const markers = buildMarkers(primary.buy_signals, primary.sell_signals);

  const navRowsA = resA ? resA.kline.data || [] : [];
  const navRowsB = resB ? resB.kline.data || [] : [];
  const navA = new Array(navRowsA.length);
  const navB = new Array(navRowsB.length);
  let nA = 0, nB = 0;
  navRowsA.forEach((r) => { if (r.nav != null && !Number.isNaN(r.nav)) navA[nA++] = { time: toUnix(r.timestamp), value: r.nav }; });
  navRowsB.forEach((r) => { if (r.nav != null && !Number.isNaN(r.nav)) navB[nB++] = { time: toUnix(r.timestamp), value: r.nav }; });
  navA.length = nA;
  navB.length = nB;

  if (state._batchSetRaf) cancelAnimationFrame(state._batchSetRaf);
  state._batchSetRaf = requestAnimationFrame(() => {
    state._batchSetRaf = 0;

    state.candlestickSeries.setData(built.candles);
    state.maSeries.maFast.setData(built.maFast);
    state.maSeries.maSlow.setData(built.maSlow);
    state.macdDif.setData(built.difData);
    state.macdDea.setData(built.deaData);
    state.macdHistogram.setData(built.histData);

    state.navSeriesA.setData(navA);
    state.navSeriesA.applyOptions({ title: "策略 A", visible: !!resA });
    state.navSeriesB.setData(navB);
    state.navSeriesB.applyOptions({ title: "策略 B", visible: !!resB });

    if (state.candlestickSeries.setMarkers) {
      state.candlestickSeries.setMarkers(markers);
    }

    if (built.candles.length) {
      state.priceChart.timeScale().fitContent();
      state.macdChart.timeScale().fitContent();
      state.navChart.timeScale().fitContent();
    }

    renderCompareMetrics(resA ? resA.metrics : null, resB ? resB.metrics : null);
    $("chartTag").textContent = `（主图：策略 ${primaryLabel}）`;
    $("chartTag").style.color = primaryLabel === "A" ? "#7cc4ff" : "#ffab91";
  });
}

function renderSingleMetrics(m) {
  const map = [
    ["mFinal", m.final_nav, (v) => v.toLocaleString()],
    ["mReturn", m.total_return_pct, (v) => `${v.toFixed(2)}%`, true],
    ["mAnnual", m.annual_return_pct, (v) => `${v.toFixed(2)}%`, true],
    ["mDD", m.max_drawdown_pct, (v) => `${v.toFixed(2)}%`, true, true],
    ["mVol", m.volatility_pct, (v) => `${v.toFixed(2)}%`],
    ["mSharpe", m.sharpe_ratio, (v) => v.toFixed(3)],
    ["mTrades", m.total_trades, (v) => v],
    ["mWinRate", m.win_rate_pct, (v) => `${v.toFixed(2)}%`, true],
    ["mAvgPnl", m.avg_trade_pnl_pct, (v) => `${v.toFixed(2)}%`, true],
  ];
  map.forEach(([id, value, fmt, colored, invert]) => {
    const el = $(id);
    if (value == null) { el.textContent = "-"; el.className = ""; return; }
    el.textContent = fmt(value);
    if (colored) {
      el.className = value > 0 ? (invert ? "negative" : "positive") : value < 0 ? (invert ? "positive" : "negative") : "";
    }
  });
}

function renderCompareMetrics(mA, mB) {
  const renderCol = (prefix, m) => {
    const fields = [
      ["Final", "final_nav", (v) => v.toLocaleString()],
      ["Return", "total_return_pct", (v) => `${v.toFixed(2)}%`, true],
      ["Annual", "annual_return_pct", (v) => `${v.toFixed(2)}%`, true],
      ["DD", "max_drawdown_pct", (v) => `${v.toFixed(2)}%`, true, true],
      ["Vol", "volatility_pct", (v) => `${v.toFixed(2)}%`],
      ["Sharpe", "sharpe_ratio", (v) => v.toFixed(3)],
      ["Trades", "total_trades", (v) => v],
      ["WinRate", "win_rate_pct", (v) => `${v.toFixed(2)}%`, true],
    ];
    fields.forEach(([suffix, key, fmt, colored, invert]) => {
      const el = $(`c${prefix}_${suffix}`);
      const value = m ? m[key] : null;
      if (value == null) { el.textContent = "-"; el.className = ""; return; }
      el.textContent = fmt(value);
      if (colored) {
        el.className = value > 0 ? (invert ? "negative" : "positive") : value < 0 ? (invert ? "positive" : "negative") : "";
      }
    });
  };
  renderCol("A", mA);
  renderCol("B", mB);
}

function setCompareMode(enabled) {
  state._compareMode = !!enabled;
  $("strategyBCard").style.display = enabled ? "" : "none";
  $("metricsSingle").style.display = enabled ? "none" : "";
  $("metricsCompare").style.display = enabled ? "" : "none";
}

async function runBacktest() {
  setStatus(state._compareMode ? "并发回测中..." : "回测中...");
  try {
    if (state._compareMode) {
      const base = buildBasePayload();
      const payload = {
        ...base,
        strategy_a: buildStrategyConfig("A"),
        strategy_b: buildStrategyConfig("B"),
      };
      if (!payload.symbol) { setStatus("请选择品种", true); return; }
      const res = await fetch(`${API_BASE}/api/backtest/compare`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok || data.error) { setStatus(data.error || "回测失败", true); return; }
      renderCompareResult(data);
      const msgs = [];
      if (data.strategy_a) msgs.push(`A: ${data.strategy_a.metrics.total_return_pct}%`);
      if (data.strategy_b) msgs.push(`B: ${data.strategy_b.metrics.total_return_pct}%`);
      setStatus(`对比完成 · ${msgs.join("  |  ")}`);
    } else {
      const base = buildBasePayload();
      const cfgA = buildStrategyConfig("A");
      const payload = { ...base, ...cfgA };
      if (!payload.symbol) { setStatus("请选择品种", true); return; }
      const res = await fetch(`${API_BASE}/api/backtest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok || data.error) { setStatus(data.error || "回测失败", true); return; }
      renderSingleResult(data);
      setStatus("回测完成");
    }
  } catch (e) {
    console.error(e);
    setStatus("请求错误：" + e.message, true);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initCharts();
  loadSymbols();
  $("runBtn").addEventListener("click", runBacktest);
  $("compareMode").addEventListener("change", (e) => {
    setCompareMode(e.target.checked);
  });
});
