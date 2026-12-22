(function () {
  "use strict";

  const MC_LABELS = {
    ro: { S0_Baseline: "S0: Baseline (Politici Curente)", S1_PBSNTM_Mixt_28: "S1: Consolidare Mixtă PBSNTM (-2.8%)" },
    en: { S0_Baseline: "S0: Baseline (Current Policies)", S1_PBSNTM_Mixt_28: "S1: Mixed Consolidation PBSNTM (-2.8%)" }
  };

  let currentLang = "ro";

  function byId(id) {
    return document.getElementById(id);
  }

  function renderPlot(divId, figObj) {
    if (!figObj || typeof Plotly === "undefined") return;
    const target = byId(divId);
    if (!target) return;
    Plotly.react(target, figObj.data, figObj.layout, { responsive: true, displaylogo: false });
  }

  function syncDropdownLabels(lang) {
    const sel = byId("mcScenSelect");
    if (!sel) return;
    Array.from(sel.options).forEach(function (opt) {
      if (MC_LABELS[lang][opt.value]) {
        opt.textContent = MC_LABELS[lang][opt.value];
      }
    });
  }

  function syncBibtex(lang) {
    const bibEl = byId("bibText");
    if (!bibEl) return;
    const titleLine = lang === "en"
      ? "  title       = {Integrated Modeling of Romania's Consolidated General Budget, Deficit Financing, and Public Debt Sustainability (2024--2031)},"
      : "  title       = {Modelarea Integrată a Bugetului General Consolidat, a Finanțării Deficitului și a Sustenabilității Datoriei Publice în România (2024--2031)},";
    bibEl.textContent = [
      "@techreport{codirlasu2026robgc,",
      "  author      = {Codirlașu, Adrian},",
      titleLine,
      "  year        = {2026},",
      "  url         = {https://adicodirlasu.github.io/ro-budget-model/},",
      "  note        = {Coupled Cash--ESA 2010--GFN--DSA Fixed-Point & Cholesky Monte Carlo Pipeline}",
      "}"
    ].join("\n");
  }

  function getActiveTabId() {
    const activeBtn = document.querySelector("#dashTabs button.active");
    return activeBtn ? activeBtn.getAttribute("data-tab") : "t-scen";
  }

  function renderActiveTab(tabId) {
    const pane = byId(tabId);
    if (!pane || typeof CHARTS_BY_LANG === "undefined") return;
    const pack = CHARTS_BY_LANG[currentLang] || CHARTS_BY_LANG.ro;

    if (tabId === "t-scen") {
      renderPlot("fig_scen_esa", pack.static.fig_scen_esa);
      renderPlot("fig_scen_debt", pack.static.fig_scen_debt);
      renderPlot("fig_scen_int_gfn", pack.static.fig_scen_int_gfn);
    } else if (tabId === "t-mc") {
      const sc = byId("mcScenSelect").value;
      renderPlot("fig_mc_debt", pack.mc[sc].debt);
      renderPlot("fig_mc_esa", pack.mc[sc].esa);
      renderPlot("fig_mc_gfn", pack.mc[sc].gfn);
      renderPlot("fig_mc_probs", pack.static.fig_mc_probs);
    } else if (tabId === "t-bgc") {
      renderPlot("fig_bgc_rev_exp", pack.static.fig_bgc_rev_exp);
      renderPlot("fig_eu_funds", pack.static.fig_eu_funds);
      renderPlot("fig_pbsntm_rules", pack.static.fig_pbsntm_rules);
      renderPlot("fig_nowcast_ytd", pack.static.fig_nowcast_ytd);
    } else if (tabId === "t-fin") {
      renderPlot("fig_gfn_mix", pack.static.fig_gfn_mix);
      renderPlot("fig_snowball", pack.static.fig_snowball);
      renderPlot("fig_rates_nexus", pack.static.fig_rates_nexus);
    } else if (tabId === "t-val") {
      renderPlot("fig_tornado", pack.static.fig_tornado);
      renderPlot("fig_insample", pack.static.fig_insample);
    }

    if (typeof Plotly !== "undefined") {
      pane.querySelectorAll(".js-plotly-plot").forEach(function (el) {
        Plotly.Plots.resize(el);
      });
    }
  }

  function fmtSigned(val, decimals, suffix) {
    return (val >= 0 ? "+" : "") + val.toFixed(decimals) + suffix;
  }

  function updateSimulator() {
    if (typeof SIM_DATA === "undefined" || typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const gdp = parseFloat(byId("slGdp").value);
    const vat = parseFloat(byId("slVat").value);
    const vatGap = parseFloat(byId("slVatGap").value);
    const spread = parseFloat(byId("slSpread").value);
    const fx = parseFloat(byId("slFx").value);

    byId("valGdp").textContent = fmtSigned(gdp, 1, " pp/an");
    byId("valVat").textContent = fmtSigned(vat, 1, " pp");
    byId("valVatGap").textContent = fmtSigned(vatGap, 1, " pp/an");
    byId("valSpread").textContent = fmtSigned(spread, 0, " bps");
    byId("valFx").textContent = fmtSigned(fx, 1, "%");

    const years = SIM_DATA.years;
    const n = years.length;
    const simDebt = [];
    const simEsa = [];
    const simGfn = [];
    const simDob = [];

    const cGdp = [], cVat = [], cGap = [], cSpr = [], cFx = [];
    for (let i = 0; i < n; i++) {
      const fGdp = gdp;
      const fVat = vat;
      const fGap = vatGap;
      const fSpr = spread / 100.0;
      const fFx = fx / 5.0;

      const dDebt =
        fGdp * SIM_DATA.impulses.gdp.debt[i] +
        fVat * SIM_DATA.impulses.vat.debt[i] +
        fGap * SIM_DATA.impulses.vat_gap.debt[i] +
        fSpr * SIM_DATA.impulses.spread.debt[i] +
        fFx * SIM_DATA.impulses.fx.debt[i];

      const eGdp = fGdp * SIM_DATA.impulses.gdp.esa[i];
      const eVat = fVat * SIM_DATA.impulses.vat.esa[i];
      const eGap = fGap * SIM_DATA.impulses.vat_gap.esa[i];
      const eSpr = fSpr * SIM_DATA.impulses.spread.esa[i];
      const eFx = fFx * SIM_DATA.impulses.fx.esa[i];

      const dGfn =
        fGdp * SIM_DATA.impulses.gdp.gfn[i] +
        fVat * SIM_DATA.impulses.vat.gfn[i] +
        fGap * SIM_DATA.impulses.vat_gap.gfn[i] +
        fSpr * SIM_DATA.impulses.spread.gfn[i] +
        fFx * SIM_DATA.impulses.fx.gfn[i];

      const dDob =
        fGdp * SIM_DATA.impulses.gdp.dobanzi[i] +
        fVat * SIM_DATA.impulses.vat.dobanzi[i] +
        fGap * SIM_DATA.impulses.vat_gap.dobanzi[i] +
        fSpr * SIM_DATA.impulses.spread.dobanzi[i] +
        fFx * SIM_DATA.impulses.fx.dobanzi[i];

      simDebt.push(Number((SIM_DATA.baseline_debt[i] + dDebt).toFixed(2)));
      simEsa.push(Number((SIM_DATA.baseline_esa[i] + eGdp + eVat + eGap + eSpr + eFx).toFixed(2)));
      simGfn.push(Number((SIM_DATA.baseline_gfn[i] + dGfn).toFixed(2)));
      simDob.push(Number((SIM_DATA.baseline_dobanzi[i] + dDob).toFixed(2)));

      cGdp.push(Number(eGdp.toFixed(3)));
      cVat.push(Number(eVat.toFixed(3)));
      cGap.push(Number(eGap.toFixed(3)));
      cSpr.push(Number(eSpr.toFixed(3)));
      cFx.push(Number(eFx.toFixed(3)));
    }

    const last = n - 1;
    const dDebt31 = simDebt[last] - SIM_DATA.baseline_debt[last];
    byId("simEsa31").textContent = simEsa[last].toFixed(2) + "% PIB";
    byId("simDebt31").textContent = simDebt[last].toFixed(2) + "% PIB";
    byId("simGfn31").textContent = simGfn[last].toFixed(2) + "% PIB";
    byId("simDob31").textContent = simDob[last].toFixed(1) + (en ? " bn RON" : " mld. RON");
    byId("simDeltaDebt31").textContent = fmtSigned(dDebt31, 2, " pp");

    const simColor = dDebt31 > 0.25 ? "#C62828" : (dDebt31 < -0.25 ? "#2E7D32" : "#1E5B88");
    const traces = [
      {
        type: "scatter", mode: "lines", x: years, y: SIM_DATA.mc_debt_p10,
        line: { width: 0 }, showlegend: false, hoverinfo: "skip", xaxis: "x", yaxis: "y"
      },
      {
        type: "scatter", mode: "lines", name: en ? "Baseline MC P10–P90" : "Bandă MC P10–P90 Baseline",
        x: years, y: SIM_DATA.mc_debt_p90, fill: "tonexty", fillcolor: "rgba(30,91,136,0.12)",
        line: { width: 0 }, xaxis: "x", yaxis: "y"
      },
      {
        type: "scatter", mode: "lines", name: en ? "S0 Baseline Debt" : "Datorie S0 Baseline",
        x: years, y: SIM_DATA.baseline_debt, line: { color: "#64748B", width: 2, dash: "dot" }, xaxis: "x", yaxis: "y"
      },
      {
        type: "scatter", mode: "lines+markers", name: en ? "Simulated EDP Debt" : "Datorie EDP Simulată",
        x: years, y: simDebt, line: { color: simColor, width: 3 }, marker: { size: 7 }, xaxis: "x", yaxis: "y"
      },
      { type: "bar", name: en ? "Real GDP" : "PIB real", x: years, y: cGdp, marker: { color: "#1E5B88" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "VAT rate" : "Cotă TVA", x: years, y: cVat, marker: { color: "#2E7D32" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "VAT Gap" : "Gap TVA", x: years, y: cGap, marker: { color: "#0F766E" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "Spread" : "Spread ASW", x: years, y: cSpr, marker: { color: "#C62828" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: "EUR/RON", x: years, y: cFx, marker: { color: "#D97706" }, xaxis: "x2", yaxis: "y2" }
    ];

    const layout = {
      title: {
        text: en
          ? "Simulated EDP Public Debt (% GDP) & Lever Contributions to Δ ESA Balance (pp GDP)"
          : "Datorie Publică EDP Simulată (% PIB) și Contribuțiile Pârghiilor la Δ Sold ESA (pp PIB)",
        font: { size: 14, color: "#0B1F33" }
      },
      height: 500,
      template: "plotly_white",
      barmode: "relative",
      hovermode: "x unified",
      xaxis: { domain: [0, 1], anchor: "y", showticklabels: false, dtick: 1 },
      yaxis: { domain: [0.40, 1.0], anchor: "x", title: en ? "Debt (% GDP)" : "Datorie (% PIB)" },
      xaxis2: { domain: [0, 1], anchor: "y2", dtick: 1 },
      yaxis2: { domain: [0.0, 0.32], anchor: "x2", title: en ? "Δ ESA (pp)" : "Δ ESA (pp)" },
      shapes: [
        {
          type: "line", xref: "paper", yref: "y", x0: 0, x1: 1, y0: 60.0, y1: 60.0,
          line: { color: "#D97706", width: 1.3, dash: "dash" }
        },
        {
          type: "line", xref: "paper", yref: "y", x0: 0, x1: 1, y0: 70.0, y1: 70.0,
          line: { color: "#C62828", width: 1.3, dash: "dot" }
        }
      ],
      margin: { l: 58, r: 20, t: 50, b: 84 },
      legend: { orientation: "h", y: -0.20, x: 0.5, xanchor: "center", font: { size: 11 } }
    };
    Plotly.react(byId("fig_sim_main"), traces, layout, { responsive: true, displaylogo: false });
  }

  function setLanguage(lang) {
    currentLang = lang === "en" ? "en" : "ro";
    document.body.classList.remove("lang-ro", "lang-en");
    document.body.classList.add("lang-" + currentLang);
    document.documentElement.lang = currentLang;
    document.title = currentLang === "en"
      ? "RO-BGC / DSA — Romania Integrated Budget & Public Debt Model (2024–2031)"
      : "RO-BGC / DSA — Model Integrat Buget, Finanțare și Datorie Publică România (2024–2031)";
    byId("btnLangRo").classList.toggle("active", currentLang === "ro");
    byId("btnLangEn").classList.toggle("active", currentLang === "en");
    try { localStorage.setItem("ro_bgc_lang", currentLang); } catch (_err) {}
    syncDropdownLabels(currentLang);
    syncBibtex(currentLang);
    renderActiveTab(getActiveTabId());
    updateSimulator();
  }

  function bindEvents() {
    byId("btnLangRo").addEventListener("click", function () { setLanguage("ro"); });
    byId("btnLangEn").addEventListener("click", function () { setLanguage("en"); });

    document.querySelectorAll("#dashTabs button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#dashTabs button").forEach(function (b) { b.classList.remove("active"); });
        document.querySelectorAll(".tab-pane").forEach(function (p) { p.classList.remove("active"); });
        btn.classList.add("active");
        const target = btn.getAttribute("data-tab");
        byId(target).classList.add("active");
        renderActiveTab(target);
      });
    });

    byId("mcScenSelect").addEventListener("change", function () { renderActiveTab("t-mc"); });

    ["slGdp", "slVat", "slVatGap", "slSpread", "slFx"].forEach(function (id) {
      byId(id).addEventListener("input", updateSimulator);
    });

    byId("btnBase").addEventListener("click", function () {
      byId("slGdp").value = "0"; byId("slVat").value = "0"; byId("slVatGap").value = "0";
      byId("slSpread").value = "0"; byId("slFx").value = "0";
      updateSimulator();
    });
    byId("btnConsS1").addEventListener("click", function () {
      byId("slGdp").value = "0"; byId("slVat").value = "1"; byId("slVatGap").value = "0.7";
      byId("slSpread").value = "-25"; byId("slFx").value = "0";
      updateSimulator();
    });
    byId("btnStag").addEventListener("click", function () {
      byId("slGdp").value = "-1.5"; byId("slVat").value = "0"; byId("slVatGap").value = "0";
      byId("slSpread").value = "100"; byId("slFx").value = "5";
      updateSimulator();
    });
    byId("btnJunk").addEventListener("click", function () {
      byId("slGdp").value = "-1.0"; byId("slVat").value = "0"; byId("slVatGap").value = "0";
      byId("slSpread").value = "225"; byId("slFx").value = "10";
      updateSimulator();
    });

    byId("btnCopyBib").addEventListener("click", function () {
      const txt = byId("bibText").textContent;
      const status = byId("copyStatus");
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () {
          status.textContent = currentLang === "en"
            ? "BibTeX citation copied to clipboard."
            : "Citarea BibTeX a fost copiată în clipboard.";
        }).catch(function () {
          status.textContent = currentLang === "en"
            ? "Please select and copy the BibTeX block manually."
            : "Selectați manual blocul BibTeX de mai sus.";
        });
      } else {
        status.textContent = currentLang === "en"
          ? "Please select and copy the BibTeX block manually."
          : "Selectați manual blocul BibTeX de mai sus.";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    bindEvents();
    const urlLang = new URLSearchParams(window.location.search).get("lang");
    let initLang = "ro";
    try {
      initLang = (urlLang === "en" || urlLang === "ro") ? urlLang : (localStorage.getItem("ro_bgc_lang") || "ro");
    } catch (_err) {
      if (urlLang === "en") initLang = "en";
    }
    setLanguage(initLang);
  });
})();
