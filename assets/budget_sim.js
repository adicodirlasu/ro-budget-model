(function () {
  "use strict";

  const YEARS_ALL = [2024, 2025, 2026, 2027, 2028, 2029, 2030, 2031];
  const YEARS_FCT = [2026, 2027, 2028, 2029, 2030, 2031];
  const CORE_REV_COLS = ["TVA", "ACCIZE", "IMPOZIT_PROFIT", "IMPOZIT_VENIT", "CONTRIBUTII", "VEN_NEFISCALE"];
  const CORE_EXP_COLS = ["PERSONAL", "BUNURI_SERVICII", "DOBANZI", "SUBVENTII", "ASISTENTA_SOCIALA", "CAPITAL"];

  const ALLOWED_REGIMES = ["cnsp_baseline", "internal_models_baseline", "internal_models_adverse", "internal_models_favorable"];
  const ALLOWED_START_YEARS = [2026, 2027, 2028];
  const ALLOWED_PENSION_MODES = ["capped_pbsntm", "statutory_l360"];
  const ALLOWED_UNITS = ["bln", "mln", "pct_gdp", "yoy", "d_bln", "d_pp"];
  const ALLOWED_CATS = ["all", "rev", "exp", "esa", "fin"];

  let currentLang = "ro";
  let lastBaselinePanel = null;
  let lastSimPanel = null;
  let lastMonthlyPanel = null;
  let parityReport = { ok: true, maxErrMron: 0 };

  function byId(id) {
    return document.getElementById(id);
  }

  function clampNum(val, lo, hi, fallback) {
    const n = Number(val);
    if (!Number.isFinite(n)) return fallback;
    return Math.min(hi, Math.max(lo, n));
  }

  function cfgVal(obj, key, fallback) {
    if (!obj) return fallback;
    if (Object.prototype.hasOwnProperty.call(obj, key) && obj[key] !== undefined && obj[key] !== null) {
      return obj[key];
    }
    const sk = String(key);
    if (Object.prototype.hasOwnProperty.call(obj, sk) && obj[sk] !== undefined && obj[sk] !== null) {
      return obj[sk];
    }
    return fallback;
  }

  function getYearOv(ov, key, year, fallback) {
    if (!ov || !Object.prototype.hasOwnProperty.call(ov, key) || ov[key] === null || ov[key] === undefined) {
      return fallback;
    }
    const v = ov[key];
    if (typeof v === "object") {
      return Number(cfgVal(v, year, fallback));
    }
    return Number(v);
  }

  function getOptYearOv(ov, key, year) {
    if (!ov || !Object.prototype.hasOwnProperty.call(ov, key) || ov[key] === null || ov[key] === undefined) {
      return null;
    }
    const v = ov[key];
    if (typeof v === "object") {
      if (Object.prototype.hasOwnProperty.call(v, year)) return Number(v[year]);
      const sk = String(year);
      if (Object.prototype.hasOwnProperty.call(v, sk)) return Number(v[sk]);
      return null;
    }
    return Number(v);
  }

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  /* =========================================================================
     EXACT JS PORT OF THE 8-MODULE COUPLED RO-BGC / DSA FIXED-POINT SOLVER
     ========================================================================= */

  function buildMacroMap(macroOverride) {
    const baseAnnual = BUDGET_MODEL_PARAMS.macro_cfg.annual;
    const ov = macroOverride || {};
    const out = {};
    for (let i = 0; i < YEARS_ALL.length; i++) {
      const y = YEARS_ALL[i];
      const src = cfgVal(baseAnnual, y, {});
      const row = { year: y };
      const keys = Object.keys(src);
      for (let k = 0; k < keys.length; k++) {
        const key = keys[k];
        row[key] = typeof src[key] === "boolean" ? src[key] : Number(src[key]);
      }
      const yOv = cfgVal(ov, y, null);
      if (yOv && typeof yOv === "object") {
        const okeys = Object.keys(yOv);
        for (let k = 0; k < okeys.length; k++) {
          row[okeys[k]] = Number(yOv[okeys[k]]);
        }
      }
      out[y] = row;
    }
    return out;
  }

  function effectiveVatRate(year, vatStdDeltaPp, vatRedDeltaPp) {
    const vatCfg = BUDGET_MODEL_PARAMS.tax_cfg.vat || {};
    const std2024 = Number(vatCfg.standard_rate_2024 || 0.19);
    const std2025H1 = Number(vatCfg.standard_rate_2025_h1 || 0.19);
    const std2025Aug = Number(vatCfg.standard_rate_2025_from_aug || 0.21);
    const std2026 = Number(vatCfg.standard_rate_2026 || 0.21);
    const std2027 = Number(vatCfg.standard_rate_2027 || 0.21);
    const redPre = 0.085;
    const redPost = Number(vatCfg.reduced_rate_from_aug_2025 || 0.11);

    let baseRate;
    if (year <= 2024) {
      baseRate = 0.65 * std2024 + 0.35 * redPre;
    } else if (year === 2025) {
      const h1 = 0.65 * std2025H1 + 0.35 * redPre;
      const aug = 0.68 * std2025Aug + 0.32 * redPost;
      baseRate = (7.0 / 12.0) * h1 + (5.0 / 12.0) * aug;
    } else if (year === 2026) {
      baseRate = 0.68 * std2026 + 0.32 * redPost;
    } else {
      baseRate = 0.68 * std2027 + 0.32 * redPost;
    }
    return Math.max(0.01, baseRate + 0.68 * (vatStdDeltaPp / 100.0) + 0.32 * (vatRedDeltaPp / 100.0));
  }

  function projectEuFunds(years, macroMap, ov) {
    const sched = BUDGET_MODEL_PARAMS.eu_cfg.annual_schedule_mron;
    const out = {};
    for (let i = 0; i < years.length; i++) {
      const y = years[i];
      const e = cfgVal(sched, y, null);
      const mCoh = getYearOv(ov, "eu_cohesion_mult", y, 1.0);
      const mPgr = getYearOv(ov, "pnrr_grant_mult", y, 1.0);
      const mPln = getYearOv(ov, "pnrr_loan_mult", y, 1.0);
      const mSafe = getYearOv(ov, "safe_loan_mult", y, 1.0);
      const matched = getYearOv(ov, "eu_grant_matched_shock_mron", y, 0.0);
      const loanSh = getYearOv(ov, "eu_loan_shock_mron", y, 0.0);

      const cohExp = Number(e.cohesion_fen_exp) * mCoh + matched;
      let cohRev;
      if (ov && Object.prototype.hasOwnProperty.call(ov, "eu_reimbursement_rate_override")) {
        cohRev = cohExp * getYearOv(ov, "eu_reimbursement_rate_override", y, 0.80);
      } else {
        cohRev = Number(e.cohesion_eu_rev) * mCoh + matched;
      }
      const pgrExp = Number(e.pnrr_grant_exp) * mPgr;
      const pgrRev = Number(e.pnrr_grant_rev) * mPgr;
      const plnExp = Number(e.pnrr_loan_exp) * mPln + loanSh;
      const safeExp = Number(e.safe_loan_exp) * mSafe;
      const nonEu = Number(e.non_eu_cap_don_rev);

      const euGrantRev = cohRev + pgrRev;
      const euGrantExp = cohExp + pgrExp;
      const euCofin = euGrantExp - euGrantRev;
      const euLoanExp = plnExp + safeExp;
      const euTotalExp = euGrantExp + euLoanExp;
      const gdp = macroMap[y].nominal_gdp_mron;

      out[y] = {
        year: y,
        UE_COHESION_GRANT_REV: cohRev,
        UE_PNRR_GRANT_REV: pgrRev,
        NON_EU_CAP_DON_REV: nonEu,
        UE_TOTAL_GRANT_REV: euGrantRev,
        UE_FEN_EXP: cohExp,
        UE_PNRR_GRANT_EXP: pgrExp,
        UE_PNRR_LOAN_EXP: plnExp,
        SAFE_LOAN_EXP: safeExp,
        UE_GRANT_EXP_TOTAL: euGrantExp,
        UE_NATIONAL_COFIN_AND_LAG: euCofin,
        UE_LOAN_EXP_TOTAL: euLoanExp,
        UE_TOTAL_EXP: euTotalExp,
        UE_NET_DEFICIT_IMPACT: euGrantRev - euTotalExp,
        UE_TOTAL_GRANT_REV_PCT_GDP: euGrantRev / gdp * 100.0,
        UE_TOTAL_EXP_PCT_GDP: euTotalExp / gdp * 100.0,
        UE_NET_DEFICIT_IMPACT_PCT_GDP: (euGrantRev - euTotalExp) / gdp * 100.0
      };
    }
    return out;
  }

  function projectRevenues(base2025, macroMap, euMap, ov) {
    const elCfg = BUDGET_MODEL_PARAMS.cal_cfg.revenues.elasticities_structural;
    const epsTva = Number(elCfg.TVA.model_default);
    const epsContr = Number(elCfg.CONTRIBUTII.model_default);
    const epsPit = Number(elCfg.IMPOZIT_VENIT.model_default);
    const epsCit = Number(elCfg.IMPOZIT_PROFIT.model_default);
    const epsAcc = Number(elCfg.ACCIZE.model_default_volume);
    const epsNef = Number(elCfg.VEN_NEFISCALE.model_default);

    const bT = Number(elCfg.IMPOZIT_PROFIT.lag_betas.t);
    const bTm1 = Number(elCfg.IMPOZIT_PROFIT.lag_betas.t_minus_1);
    const wCitT = bT / (bT + bTm1);
    const wCitTm1 = bTm1 / (bT + bTm1);

    const vatGapDef = { 2025: 0.0, 2026: 1.8, 2027: 0.4, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0 };
    const contrDef = { 2025: 1.2, 2026: 2.3, 2027: 0.5, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0 };
    const pitDef = { 2025: 10.5, 2026: 3.4, 2027: 0.0, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0 };
    const citDef = { 2025: 1.5, 2026: 1.2, 2027: -2.5, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0 };
    const accDef = { 2025: -0.5, 2026: -4.5, 2027: 0.5, 2028: 0.5, 2029: 0.0, 2030: 0.0, 2031: 0.0 };
    const nefDef = { 2025: 5.5, 2026: -9.5, 2027: 1.5, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0 };
    const propDef = { 2025: 10.0, 2026: 28.0, 2027: 2.0, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0 };

    const gNom = {};
    for (let i = 0; i < YEARS_ALL.length; i++) {
      const y = YEARS_ALL[i];
      if (i === 0) {
        gNom[y] = (1 + macroMap[y].real_gdp_growth_pct / 100.0) * (1 + macroMap[y].gdp_deflator_pct / 100.0) - 1.0;
      } else {
        const yp = YEARS_ALL[i - 1];
        gNom[y] = macroMap[y].nominal_gdp_mron / macroMap[yp].nominal_gdp_mron - 1.0;
      }
    }

    const out = {};
    let prev = null;
    let prevVatRate = effectiveVatRate(2025, 0.0, 0.0);
    let prevGap = Number(BUDGET_MODEL_PARAMS.tax_cfg.vat.compliance_gap_baseline || 0.30);
    let prevPitLvl = 0.0;
    let prevCitLvl = 0.0;
    let prevScLvl = 0.0;
    let prevDivLvl = 0.0;
    let prevExcLvl = 0.0;
    let prevPropLvl = 0.0;

    for (let y = 2025; y <= 2031; y++) {
      const m = macroMap[y];
      const eu = euMap[y];
      const gdp = m.nominal_gdp_mron;
      let cur;

      if (y === 2025) {
        cur = {
          TVA: Number(base2025.TVA),
          ACCIZE: Number(base2025.ACCIZE),
          IMPOZIT_PROFIT: Number(base2025.IMPOZIT_PROFIT),
          IMPOZIT_VENIT: Number(base2025.IMPOZIT_VENIT),
          PROPRIETATE: Number(base2025.PROPRIETATE),
          ALTE_FISCALE: Number(base2025.ALTE_FISCALE),
          CONTRIBUTII: Number(base2025.CONTRIBUTII),
          VEN_NEFISCALE: Number(base2025.VEN_NEFISCALE)
        };
      } else {
        const mwG = getYearOv(ov, "min_wage_hike_pct", y, 0.0) / 100.0;
        const cReal = m.private_consumption_real_pct / 100.0 + 0.06 * mwG;
        const gfcfReal = (m.gfcf_real_pct || 0.0) / 100.0;
        const cpi = m.cpi_avg_pct / 100.0 + 0.08 * mwG;
        const defl = m.gdp_deflator_pct / 100.0;
        const nomConsG = (1 + cReal) * (1 + cpi) - 1;
        const nomGfcfG = (1 + gfcfReal) * (1 + defl) - 1;
        const vatBaseG = 0.75 * nomConsG + 0.25 * nomGfcfG;

        const empG = m.employees_growth_pct / 100.0;
        const wageG = m.gross_wage_growth_pct / 100.0;
        const wageBillG = (1 + empG) * (1 + wageG) - 1 + 0.21 * mwG;

        const nomGdpG = gNom[y];
        const nomGdpGLag1 = gNom[y - 1];

        const vatPp = getYearOv(ov, "vat_standard_pp", y, 0.0);
        const vatRedPp = getYearOv(ov, "vat_reduced_pp", y, 0.0);
        const curVatRate = effectiveVatRate(y, vatPp, vatRedPp);
        const rateMult = curVatRate / prevVatRate;
        const gapStep = cfgVal(vatGapDef, y, 0.0) + getYearOv(ov, "vat_gap_reduction_pp", y, 0.0);
        const curGap = Math.max(0.10, prevGap - gapStep / 100.0);
        const compMult = (1 - curGap) / (1 - prevGap);
        const tvaVal = prev.TVA * (1 + epsTva * vatBaseG) * rateMult * compMult;
        prevVatRate = curVatRate;
        prevGap = curGap;

        const curExcLvl = getYearOv(ov, "excise_level_shift_pct", y, 0.0);
        const excLvlMult = (1 + curExcLvl / 100.0) / (1 + prevExcLvl / 100.0);
        prevExcLvl = curExcLvl;
        const accPol = (cfgVal(accDef, y, 0.0) + getYearOv(ov, "excise_discretionary_pct", y, 0.0)) / 100.0;
        const accVal = prev.ACCIZE * (1 + epsAcc * cReal) * (1 + cpi) * (1 + accPol) * excLvlMult;

        const curScLvl = getYearOv(ov, "cas_cass_rate_level_pp", y, 0.0);
        const scLvlMult = Math.max(0.10, (0.35 + curScLvl / 100.0) / (0.35 + prevScLvl / 100.0));
        prevScLvl = curScLvl;
        const contrPol = (cfgVal(contrDef, y, 0.0) + getYearOv(ov, "social_contrib_policy_pct", y, 0.0)) / 100.0;
        const contrVal = prev.CONTRIBUTII * (1 + epsContr * wageBillG) * (1 + contrPol) * scLvlMult;

        const pitPp = getYearOv(ov, "pit_rate_pp", y, 0.0);
        const pitRateMult = pitPp !== 0 ? (0.10 + pitPp / 100.0) / 0.10 : 1.0;
        const curPitLvl = getYearOv(ov, "pit_statutory_level_pp", y, 0.0);
        const pitLvlMult = Math.max(0.10, (0.10 + curPitLvl / 100.0) / (0.10 + prevPitLvl / 100.0));
        prevPitLvl = curPitLvl;
        const curDivLvl = getYearOv(ov, "dividend_statutory_level_pp", y, 0.0);
        const divLvlMult = 1.0 + 0.09 * ((0.16 + curDivLvl / 100.0) / (0.16 + prevDivLvl / 100.0) - 1.0);
        prevDivLvl = curDivLvl;
        const divPp = getYearOv(ov, "dividend_rate_pp", y, 0.0);
        const pitPol = (cfgVal(pitDef, y, 0.0) + divPp * 0.45) / 100.0;
        const pitVal = prev.IMPOZIT_VENIT * (1 + epsPit * wageBillG) * (1 + pitPol) * pitRateMult * pitLvlMult * divLvlMult;

        const citPp = getYearOv(ov, "cit_rate_pp", y, 0.0);
        const citRateMult = citPp !== 0 ? (0.16 + citPp / 100.0) / 0.16 : 1.0;
        const curCitLvl = getYearOv(ov, "cit_statutory_level_pp", y, 0.0);
        const citLvlMult = Math.max(0.10, (0.16 + curCitLvl / 100.0) / (0.16 + prevCitLvl / 100.0));
        prevCitLvl = curCitLvl;
        let citPolPct = cfgVal(citDef, y, 0.0);
        if (y === 2027 && Boolean(ov && ov.keep_imca_2027)) citPolPct = 0.0;
        const citBaseG = wCitT * nomGdpG + wCitTm1 * nomGdpGLag1;
        const citVal = prev.IMPOZIT_PROFIT * (1 + epsCit * citBaseG) * (1 + citPolPct / 100.0) * citRateMult * citLvlMult * (1 - 0.06 * mwG);

        const curPropLvl = getYearOv(ov, "property_nontax_level_pct", y, 0.0);
        const propLvlMult = (1 + curPropLvl / 100.0) / (1 + prevPropLvl / 100.0);
        prevPropLvl = curPropLvl;
        const propPol = cfgVal(propDef, y, 0.0) / 100.0;
        const propVal = prev.PROPRIETATE * (1 + cpi) * (1 + propPol) * propLvlMult;

        const alteFiscVal = prev.ALTE_FISCALE * (1 + 0.85 * nomGdpG);
        const nefPol = (cfgVal(nefDef, y, 0.0) + getYearOv(ov, "nontax_policy_pct", y, 0.0)) / 100.0;
        const nefVal = prev.VEN_NEFISCALE * (1 + epsNef * nomGdpG) * (1 + nefPol) * propLvlMult;

        cur = {
          TVA: tvaVal,
          ACCIZE: accVal,
          IMPOZIT_PROFIT: citVal,
          IMPOZIT_VENIT: pitVal,
          PROPRIETATE: propVal,
          ALTE_FISCALE: alteFiscVal,
          CONTRIBUTII: contrVal,
          VEN_NEFISCALE: nefVal
        };
      }
      prev = cur;

      const venFisc = cur.TVA + cur.ACCIZE + cur.IMPOZIT_PROFIT + cur.IMPOZIT_VENIT + cur.PROPRIETATE + cur.ALTE_FISCALE;
      const venituri = venFisc + cur.CONTRIBUTII + cur.VEN_NEFISCALE + eu.UE_COHESION_GRANT_REV + eu.UE_PNRR_GRANT_REV + eu.NON_EU_CAP_DON_REV;
      out[y] = {
        year: y,
        TVA: cur.TVA,
        ACCIZE: cur.ACCIZE,
        IMPOZIT_PROFIT: cur.IMPOZIT_PROFIT,
        IMPOZIT_VENIT: cur.IMPOZIT_VENIT,
        PROPRIETATE: cur.PROPRIETATE,
        ALTE_FISCALE: cur.ALTE_FISCALE,
        VEN_FISCALE: venFisc,
        CONTRIBUTII: cur.CONTRIBUTII,
        VEN_NEFISCALE: cur.VEN_NEFISCALE,
        UE_COHESION_GRANT_REV: eu.UE_COHESION_GRANT_REV,
        UE_PNRR_GRANT_REV: eu.UE_PNRR_GRANT_REV,
        NON_EU_CAP_DON_REV: eu.NON_EU_CAP_DON_REV,
        VENITURI: venituri,
        VENITURI_PCT_GDP: venituri / gdp * 100.0,
        VEN_FISCALE_PCT_GDP: venFisc / gdp * 100.0,
        TVA_PCT_GDP: cur.TVA / gdp * 100.0,
        CONTRIBUTII_PCT_GDP: cur.CONTRIBUTII / gdp * 100.0
      };
    }
    return out;
  }

  function projectExpenditures(base2025, macroMap, euMap, intOv, ov) {
    const expCfg = BUDGET_MODEL_PARAMS.exp_cfg;
    const pMode = String((ov && ov.pension_mode) || expCfg.asistenta_sociala.pension_mode);
    const vprTbl = expCfg.asistenta_sociala.vpr_growth_pct[pMode];
    const pShare = Number(expCfg.metadata.pension_share_of_social_base || 0.68);
    const pop65Map = BUDGET_MODEL_PARAMS.pop65_growth_map;
    const provInt = expCfg.interest_provisional_phase3.provisional_mron;

    const out = {};
    let prev = null;
    let prevOtherSocLvl = 0.0;
    let prevBsSubLvl = 0.0;
    let prevCapLvl = 0.0;

    for (let y = 2025; y <= 2031; y++) {
      const m = macroMap[y];
      const eu = euMap[y];
      const gdp = m.nominal_gdp_mron;
      const cpi = m.cpi_avg_pct / 100.0;
      const hasIntOv = intOv && (Object.prototype.hasOwnProperty.call(intOv, y) || Object.prototype.hasOwnProperty.call(intOv, String(y)));
      const dobVal = hasIntOv ? Number(cfgVal(intOv, y, 0.0)) : Number(cfgVal(provInt, y, 0.0));
      let cur;

      if (y === 2025) {
        const ab = Number(base2025.ASISTENTA_SOCIALA);
        cur = {
          PERSONAL: Number(base2025.PERSONAL),
          BUNURI_SERVICII: Number(base2025.BUNURI_SERVICII),
          DOBANZI: hasIntOv ? dobVal : Number(base2025.DOBANZI),
          SUBVENTII: Number(base2025.SUBVENTII),
          PENSII_TOTAL: ab * pShare,
          ALTE_PRESTATII_SOCIALE: ab * (1 - pShare),
          ASISTENTA_SOCIALA: ab,
          CAPITAL: Number(base2025.CAPITAL),
          ALTE_TRANSFERURI: Number(base2025.ALTE_TRANSFERURI),
          ALTE_CHELTUIELI_NET: Number(base2025.ALTE_CHELTUIELI_NET)
        };
      } else {
        const mwG = (getOptYearOv(ov, "min_wage_hike_pct", y) || 0.0) / 100.0;
        const cpiEff = cpi + 0.08 * mwG;

        const empOv = getOptYearOv(ov, "public_employment_growth_override_pct", y);
        const empD = getOptYearOv(ov, "public_emp_delta_pp", y) || 0.0;
        const empG = ((empOv !== null ? empOv : Number(cfgVal(expCfg.personal.public_employment_growth_pct, y, 0.0))) + empD) / 100.0;
        const wageOv = getOptYearOv(ov, "public_wage_growth_override_pct", y);
        const wageD = getOptYearOv(ov, "public_wage_delta_pp", y) || 0.0;
        const wageG = ((wageOv !== null ? wageOv : Number(cfgVal(expCfg.personal.public_wage_growth_pct, y, 0.0))) + wageD) / 100.0;
        const personal = prev.PERSONAL * (1 + empG) * (1 + wageG) * (1 + 0.14 * mwG);

        const curBsSub = getOptYearOv(ov, "bunuri_subventii_level_pct", y) || 0.0;
        const bsSubMult = (1 + curBsSub / 100.0) / (1 + prevBsSubLvl / 100.0);
        prevBsSubLvl = curBsSub;
        const bsRealOv = getOptYearOv(ov, "bunuri_real_growth_override_pct", y);
        const bsReal = (bsRealOv !== null ? bsRealOv : Number(cfgVal(expCfg.bunuri_servicii.real_volume_growth_pct, y, 0.0))) / 100.0;
        const bs = prev.BUNURI_SERVICII * (1 + cpiEff) * (1 + bsReal) * bsSubMult;

        const subG = Number(cfgVal(expCfg.subventii.annual_growth_pct, y, 0.0)) / 100.0;
        const sub = prev.SUBVENTII * (1 + subG) * bsSubMult;

        const vprOv = getOptYearOv(ov, "vpr_growth_override_pct", y);
        const vprD = getOptYearOv(ov, "vpr_delta_pp", y) || 0.0;
        const vprG = ((vprOv !== null ? vprOv : Number(cfgVal(vprTbl, y, 0.0))) + vprD) / 100.0;
        const carryG = Number(cfgVal(expCfg.asistenta_sociala.pension_base_carryover_or_drift_pct, y, 0.0)) / 100.0;
        const pop65G = Number(cfgVal(pop65Map, y, 0.0));
        const pensii = prev.PENSII_TOTAL * (1 + vprG) * (1 + pop65G * 0.5) * (1 + carryG);

        const curOsLvl = getOptYearOv(ov, "other_social_level_pct", y) || 0.0;
        const osMult = (1 + curOsLvl / 100.0) / (1 + prevOtherSocLvl / 100.0);
        prevOtherSocLvl = curOsLvl;
        const osReal = Number(cfgVal(expCfg.asistenta_sociala.other_social_real_growth_pct, y, 0.0)) / 100.0;
        const alteSoc = prev.ALTE_PRESTATII_SOCIALE * (1 + cpiEff) * (1 + osReal) * osMult;
        const asist = pensii + alteSoc;

        const curCapLvl = getOptYearOv(ov, "capital_level_pct", y) || 0.0;
        const capLvlMult = (1 + curCapLvl / 100.0) / (1 + prevCapLvl / 100.0);
        prevCapLvl = curCapLvl;
        const capOv = getOptYearOv(ov, "capital_growth_override_pct", y);
        const capG = (capOv !== null ? capOv : Number(cfgVal(expCfg.capital.nominal_growth_pct, y, 0.0))) / 100.0;
        const cap = prev.CAPITAL * (1 + capG) * capLvlMult;

        const trG = Number(cfgVal(expCfg.other_expenditures.alte_transferuri_growth_pct, y, 0.0)) / 100.0;
        const chG = Number(cfgVal(expCfg.other_expenditures.alte_cheltuieli_net_growth_pct, y, 0.0)) / 100.0;

        cur = {
          PERSONAL: personal,
          BUNURI_SERVICII: bs,
          DOBANZI: dobVal,
          SUBVENTII: sub,
          PENSII_TOTAL: pensii,
          ALTE_PRESTATII_SOCIALE: alteSoc,
          ASISTENTA_SOCIALA: asist,
          CAPITAL: cap,
          ALTE_TRANSFERURI: prev.ALTE_TRANSFERURI * (1 + trG),
          ALTE_CHELTUIELI_NET: prev.ALTE_CHELTUIELI_NET * (1 + chG)
        };
      }
      prev = cur;

      const chelt = cur.PERSONAL + cur.BUNURI_SERVICII + cur.DOBANZI + cur.SUBVENTII + cur.ASISTENTA_SOCIALA +
        cur.CAPITAL + eu.UE_FEN_EXP + eu.UE_PNRR_GRANT_EXP + eu.UE_PNRR_LOAN_EXP + eu.SAFE_LOAN_EXP +
        cur.ALTE_TRANSFERURI + cur.ALTE_CHELTUIELI_NET;

      out[y] = {
        year: y,
        pension_mode: pMode,
        PERSONAL: cur.PERSONAL,
        BUNURI_SERVICII: cur.BUNURI_SERVICII,
        DOBANZI: cur.DOBANZI,
        SUBVENTII: cur.SUBVENTII,
        PENSII_TOTAL: cur.PENSII_TOTAL,
        ALTE_PRESTATII_SOCIALE: cur.ALTE_PRESTATII_SOCIALE,
        ASISTENTA_SOCIALA: cur.ASISTENTA_SOCIALA,
        CAPITAL: cur.CAPITAL,
        UE_FEN_EXP: eu.UE_FEN_EXP,
        UE_PNRR_GRANT_EXP: eu.UE_PNRR_GRANT_EXP,
        UE_PNRR_LOAN_EXP: eu.UE_PNRR_LOAN_EXP,
        SAFE_LOAN_EXP: eu.SAFE_LOAN_EXP,
        ALTE_TRANSFERURI: cur.ALTE_TRANSFERURI,
        ALTE_CHELTUIELI_NET: cur.ALTE_CHELTUIELI_NET,
        CHELTUIELI: chelt,
        CHELTUIELI_PCT_GDP: chelt / gdp * 100.0
      };
    }
    return out;
  }

  function runBgcProjection(macroOv, intOv, ov) {
    const macroMap = buildMacroMap(macroOv);
    const euMap = projectEuFunds(YEARS_ALL, macroMap, ov);
    const base2024 = BUDGET_MODEL_PARAMS.base_2024_bgc;
    const base2025 = BUDGET_MODEL_PARAMS.base_2025_bgc;
    const revMap = projectRevenues(base2025, macroMap, euMap, ov);
    const expMap = projectExpenditures(base2025, macroMap, euMap, intOv, ov);
    const pShare = Number(BUDGET_MODEL_PARAMS.exp_cfg.metadata.pension_share_of_social_base || 0.68);
    const pMode = String((ov && ov.pension_mode) || BUDGET_MODEL_PARAMS.exp_cfg.asistenta_sociala.pension_mode);

    const out = {};
    for (let i = 0; i < YEARS_ALL.length; i++) {
      const y = YEARS_ALL[i];
      const m = macroMap[y];
      const eu = euMap[y];
      const gdp = m.nominal_gdp_mron;
      let r;
      if (y === 2024) {
        r = Object.assign({}, base2024, {
          year: 2024,
          pension_mode: pMode,
          PENSII_TOTAL: Number(base2024.ASISTENTA_SOCIALA) * pShare,
          ALTE_PRESTATII_SOCIALE: Number(base2024.ASISTENTA_SOCIALA) * (1 - pShare),
          UE_TOTAL_GRANT_REV: eu.UE_TOTAL_GRANT_REV,
          UE_GRANT_EXP_TOTAL: eu.UE_GRANT_EXP_TOTAL,
          UE_NATIONAL_COFIN_AND_LAG: eu.UE_NATIONAL_COFIN_AND_LAG,
          UE_LOAN_EXP_TOTAL: eu.UE_LOAN_EXP_TOTAL,
          UE_TOTAL_EXP: eu.UE_TOTAL_EXP,
          UE_NET_DEFICIT_IMPACT: eu.UE_NET_DEFICIT_IMPACT
        });
      } else {
        r = Object.assign({}, revMap[y], expMap[y], {
          year: y,
          UE_TOTAL_GRANT_REV: eu.UE_TOTAL_GRANT_REV,
          UE_GRANT_EXP_TOTAL: eu.UE_GRANT_EXP_TOTAL,
          UE_NATIONAL_COFIN_AND_LAG: eu.UE_NATIONAL_COFIN_AND_LAG,
          UE_LOAN_EXP_TOTAL: eu.UE_LOAN_EXP_TOTAL,
          UE_TOTAL_EXP: eu.UE_TOTAL_EXP,
          UE_NET_DEFICIT_IMPACT: eu.UE_NET_DEFICIT_IMPACT
        });
      }
      r.nominal_gdp_mron = gdp;
      r.real_gdp_growth_pct = m.real_gdp_growth_pct;
      r.gdp_deflator_pct = m.gdp_deflator_pct;
      r.cpi_avg_pct = m.cpi_avg_pct;
      r.eur_ron_avg = m.eur_ron_avg;
      r.output_gap_pct = m.output_gap_pct;
      r.private_consumption_real_pct = m.private_consumption_real_pct;
      r.gfcf_real_pct = m.gfcf_real_pct;
      r.gross_wage_growth_pct = m.gross_wage_growth_pct;
      r.employees_growth_pct = m.employees_growth_pct;
      r.unemployment_bim_pct = m.unemployment_bim_pct;
      r.is_observed = y <= 2025;
      r.SOLD = r.VENITURI - r.CHELTUIELI;
      r.SOLD_PRIMAR = r.SOLD + r.DOBANZI;
      r.SOLD_PCT_GDP = r.SOLD / gdp * 100.0;
      r.SOLD_PRIMAR_PCT_GDP = r.SOLD_PRIMAR / gdp * 100.0;
      r.VENITURI_PCT_GDP = r.VENITURI / gdp * 100.0;
      r.CHELTUIELI_PCT_GDP = r.CHELTUIELI / gdp * 100.0;
      out[y] = r;
    }
    return { bgcMap: out, macroMap: macroMap };
  }

  function computeEsaBridgeAndRules(bgcMap, macroMap, debtPrevMap, drmDeltaMap, ov) {
    const finCfg = BUDGET_MODEL_PARAMS.fin_cfg;
    const bridgeCfg = finCfg.cash_esa_bridge;
    const histExact = bridgeCfg.historical_exact;
    const mourreSemi = Number(BUDGET_MODEL_PARAMS.cal_cfg.revenues.mourre_semi_elasticity.ec_official_benchmark);
    const ceilPbs = BUDGET_MODEL_PARAMS.pbsntm_ceilings.pbsntm;
    const ceilEdp = BUDGET_MODEL_PARAMS.pbsntm_ceilings.edp;
    const ec24 = BUDGET_MODEL_PARAMS.ec_2024;
    const ec25 = BUDGET_MODEL_PARAMS.ec_2025;
    const accruedPct = Number(bridgeCfg.accrued_interest_wedge_pct_debt);
    const safeLag = Number(bridgeCfg.safe_delivery_timing_lag_factor);
    const payablesPct = Number(bridgeCfg.baseline_payables_other_pct_gdp);
    const drmBase = bridgeCfg.drm_baseline_incremental_mron;
    const annThresh = Number(bridgeCfg.control_account_annual_threshold_pct_gdp);
    const cumThresh = Number(bridgeCfg.control_account_cumulative_threshold_pct_gdp);

    let prevDebtApprox = Number(finCfg.initial_debt_and_buffer.debt_2025_mron);
    let prevNetPrimary = null;
    let cumDevPbs = 0.0;
    let cumDevEdp = 0.0;
    let esaOffset2025 = 43939.0;
    const out = {};

    for (let i = 0; i < YEARS_ALL.length; i++) {
      const y = YEARS_ALL[i];
      const brow = bgcMap[y];
      const gdp = macroMap[y].nominal_gdp_mron;
      const ogPct = macroMap[y].output_gap_pct;
      const cashExp = brow.CHELTUIELI;
      const cashSold = brow.SOLD;
      const cashInt = brow.DOBANZI;

      let esaB9, esaD41, accruedAdj, euSafeAdj, payablesAdj, totalWedge;
      const hx = cfgVal(histExact, y, null);
      if (hx && !(ov && ov.wedge_override)) {
        esaB9 = Number(hx.ESA_B9_MRON);
        esaD41 = Number(hx.ESA_D41_MRON);
        accruedAdj = -(esaD41 - cashInt);
        totalWedge = esaB9 - cashSold;
        euSafeAdj = 0.0;
        payablesAdj = totalWedge - accruedAdj;
      } else {
        const dOpen = debtPrevMap && debtPrevMap[y] !== undefined ? debtPrevMap[y] : prevDebtApprox;
        const accDelta = dOpen * accruedPct;
        esaD41 = cashInt + accDelta;
        accruedAdj = -accDelta;
        euSafeAdj = safeLag * (brow.SAFE_LOAN_EXP || 0.0);
        payablesAdj = (payablesPct / 100.0) * gdp;
        totalWedge = accruedAdj + euSafeAdj + payablesAdj;
        esaB9 = cashSold + totalWedge;
      }
      prevDebtApprox = prevDebtApprox - esaB9;

      let esaTe, esaTr;
      if (y === 2024) {
        esaTe = Number(ec24.expenditure_total || 762.9) * 1000.0;
        esaTr = esaTe + esaB9;
      } else if (y === 2025) {
        esaTe = Number(ec25.expenditure_total || 837.4) * 1000.0;
        esaTr = esaTe + esaB9;
      } else {
        esaTe = cashExp - totalWedge * 0.85;
        esaTr = esaTe + esaB9;
      }

      const esaB9Pct = esaB9 / gdp * 100.0;
      const esaPrimB9 = esaB9 + esaD41;
      const cabPct = esaB9Pct - mourreSemi * ogPct;
      const spbPct = cabPct + (esaD41 / gdp * 100.0);

      let netPrimaryBeforeDrm;
      if (y === 2024) {
        netPrimaryBeforeDrm = Number(ec24.national_net_primary_before_drm || 683.0) * 1000.0;
      } else if (y === 2025) {
        netPrimaryBeforeDrm = Number(ec25.national_net_primary_before_drm || 711.9) * 1000.0;
        const cp25 = cashExp - cashInt - (brow.UE_FEN_EXP + brow.UE_PNRR_GRANT_EXP);
        esaOffset2025 = netPrimaryBeforeDrm - cp25;
      } else {
        const cycUnemp = ogPct < -2.0 ? Math.max(-1000.0, -0.0005 * ogPct * gdp) : 0.0;
        const cpT = cashExp - cashInt - (brow.UE_FEN_EXP + brow.UE_PNRR_GRANT_EXP) - (payablesAdj + euSafeAdj);
        netPrimaryBeforeDrm = cpT + esaOffset2025 - cycUnemp;
      }

      const drmInc = Number(cfgVal(drmBase, y, 0.0)) + Number(cfgVal(drmDeltaMap, y, 0.0));
      const cPbs = Number(cfgVal(ceilPbs, y, 3.8));
      const cEdp = Number(cfgVal(ceilEdp, y, cPbs));
      let netExpGrowth = 14.3;
      let annDevPbs = 0.0;
      let annDevEdp = 0.0;
      if (prevNetPrimary !== null) {
        const chgAfter = (netPrimaryBeforeDrm - prevNetPrimary) - drmInc;
        netExpGrowth = (chgAfter / prevNetPrimary) * 100.0;
        annDevPbs = chgAfter - (cPbs / 100.0) * prevNetPrimary;
        annDevEdp = chgAfter - (cEdp / 100.0) * prevNetPrimary;
        cumDevPbs += annDevPbs;
        cumDevEdp += annDevEdp;
      }
      prevNetPrimary = netPrimaryBeforeDrm;

      const annDevEdpPct = annDevEdp / gdp * 100.0;
      const cumDevEdpPct = cumDevEdp / gdp * 100.0;

      out[y] = {
        year: y,
        ACCRUED_INT_ADJ_MRON: accruedAdj,
        EU_SAFE_TIMING_ADJ_MRON: euSafeAdj,
        PAYABLES_OTHER_ADJ_MRON: payablesAdj,
        CASH_TO_ESA_WEDGE_MRON: totalWedge,
        CASH_TO_ESA_WEDGE_PCT_GDP: totalWedge / gdp * 100.0,
        ESA_D41_MRON: esaD41,
        ESA_D41_PCT_GDP: esaD41 / gdp * 100.0,
        ESA_TE_MRON: esaTe,
        ESA_TR_MRON: esaTr,
        ESA_B9_MRON: esaB9,
        ESA_B9_PCT_GDP: esaB9Pct,
        ESA_PRIMARY_B9_MRON: esaPrimB9,
        ESA_PRIMARY_B9_PCT_GDP: esaPrimB9 / gdp * 100.0,
        CAB_PCT_GDP: cabPct,
        SPB_PCT_GDP: spbPct,
        NET_PRIMARY_BEFORE_DRM_MRON: netPrimaryBeforeDrm,
        DRM_INCREMENTAL_MRON: drmInc,
        NET_EXP_GROWTH_PCT: netExpGrowth,
        CEILING_PBSNTM_PCT: cPbs,
        CEILING_EDP_PCT: cEdp,
        ANNUAL_DEV_PBSNTM_PCT_GDP: annDevPbs / gdp * 100.0,
        CUMUL_DEV_PBSNTM_PCT_GDP: cumDevPbs / gdp * 100.0,
        ANNUAL_DEV_EDP_PCT_GDP: annDevEdpPct,
        CUMUL_DEV_EDP_PCT_GDP: cumDevEdpPct,
        FLAG_CTRL_ACCT_ANNUAL_BREACH: y >= 2025 && annDevEdpPct > annThresh,
        FLAG_CTRL_ACCT_CUMUL_BREACH: y >= 2025 && cumDevEdpPct > cumThresh
      };
    }
    return out;
  }

  function solveFinancingAndInterest(bgcMap, esaMap, macroMap, debtPctMap, ov) {
    const finCfg = BUDGET_MODEL_PARAMS.fin_cfg;
    const initCfg = finCfg.initial_debt_and_buffer;
    const mfCfg = finCfg.mf_existing_debt_service_snapshot;
    const instCfg = finCfg.financing_instruments;
    const mktCfg = finCfg.market_benchmarks;
    const nexusCfg = finCfg.sovereign_bank_nexus_and_pillar2;
    const spEq = BUDGET_MODEL_PARAMS.cal_cfg.financing_and_markets.spread_equation_eur_10y_asw_bps.coefs;
    const cdsEq = BUDGET_MODEL_PARAMS.cal_cfg.financing_and_markets.spread_equation_cds_5y_bps.coefs;

    const mats = instCfg.maturities_years;
    const postSnap2026 = Number(mfCfg.aug2026_post_snapshot_share_2026);
    const intrayearW = Number(instCfg.intrayear_coupon_weight);
    const resShares = Object.assign({}, instCfg.market_residual_shares);

    const cohorts = [];
    let bufferStock = Number(initCfg.treasury_buffer_2025_mron);
    let bankAssetsPrev = Number(nexusCfg.bank_assets_2025_mron);
    let banksExP2 = Number(nexusCfg.banks_ex_p2_gg_holdings_2026_q3_mron);
    const p2Share = Number(nexusCfg.domestic_absorption_weights.pillar2_share_of_transfers_in_gov_bonds);
    let p2Transfers = Number(nexusCfg.domestic_absorption_weights.pillar2_transfers_base_2025_mron);
    const banksAbsorb = Number(nexusCfg.domestic_absorption_weights.banks_residual_domestic_bond_share);
    let debtApprox = Number(initCfg.debt_2025_mron);
    const out = {};

    for (let i = 0; i < YEARS_FCT.length; i++) {
      const y = YEARS_FCT[i];
      const brow = bgcMap[y];
      const erow = esaMap[y];
      const mrow = macroMap[y];
      const gdp = mrow.nominal_gdp_mron;
      const gdpPrev = macroMap[y - 1] ? macroMap[y - 1].nominal_gdp_mron : gdp / 1.07;
      const cpi = mrow.cpi_avg_pct;
      const eurRon = mrow.eur_ron_avg;
      const sold = brow.SOLD;

      const snapFx = Number(cfgVal(mfCfg.snapshot_eur_ron, y, eurRon));
      const fxRatio = eurRon / snapFx;
      const redExInt = Number(cfgVal(mfCfg.principal_internal_mron, y, 0.0));
      const redExExt = Number(cfgVal(mfCfg.principal_external_mron, y, 0.0)) * fxRatio;
      const intExInt = Number(cfgVal(mfCfg.interest_internal_mron, y, 0.0));
      const intExExt = Number(cfgVal(mfCfg.interest_external_mron, y, 0.0)) * fxRatio;

      let redNewRon = 0.0, redNewEur = 0.0, redNewUsd = 0.0, intPrior = 0.0;
      for (let j = 0; j < cohorts.length; j++) {
        const c = cohorts[j];
        if (y <= c.maturity_year) {
          const cMult = (c.currency === "EUR" || c.currency === "USD") ? (eurRon / c.fx_at_issue) : 1.0;
          const vCurr = c.principal * cMult;
          intPrior += vCurr * (c.rate_pct / 100.0);
          if (y === c.maturity_year) {
            if (c.currency === "RON") redNewRon += vCurr;
            else if (c.currency === "EUR") redNewEur += vCurr;
            else redNewUsd += vCurr;
          }
        }
      }
      const redTotal = redExInt + redExExt + redNewRon + redNewEur + redNewUsd;
      const bufChg = Number(cfgVal(initCfg.buffer_change_baseline_mron, y, 0.0));
      bufferStock = Math.max(0.0, bufferStock + bufChg);
      const gfn = Math.max(0.0, -sold + redTotal + bufChg);

      const debtPct = debtPctMap && debtPctMap[y] !== undefined ? debtPctMap[y] : ((debtApprox - sold + bufChg) / gdp * 100.0);
      const defMag = Math.max(0.0, -erow.ESA_B9_PCT_GDP);
      const peerCds = Number(cfgVal(mktCfg.peer_cee_cds_5y_bps, y, 50.0));
      const eurIrs = Number(cfgVal(mktCfg.eur_irs_10y_pct, y, 3.0));
      const usdSofr = Number(cfgVal(mktCfg.usd_sofr_10y_pct, y, 4.0));
      const spShock = getYearOv(ov, "spread_shock_bps", y, 0.0);

      const asw10y = Math.max(50.0,
        Number(spEq.const) + Number(mktCfg.asw_10y_intercept_align_bps) +
        Number(spEq.PEER_CEE_CDS_5Y_AVG) * peerCds +
        Number(spEq.DEBT_FILL) * debtPct +
        Number(spEq.DEFICIT_MAG_PCT) * defMag +
        Number(spEq.RO_CPI_YOY) * cpi + spShock
      );
      const cds5y = Math.max(35.0,
        Number(cdsEq.const) + Number(mktCfg.cds_5y_intercept_align_bps) +
        Number(cdsEq.PEER_CEE_CDS_5Y_AVG) * peerCds +
        Number(cdsEq.DEBT_FILL) * debtPct +
        Number(cdsEq.DEFICIT_MAG_PCT) * defMag + 0.85 * spShock
      );

      const yEur10y = eurIrs + asw10y / 100.0;
      const yUsd10y = usdSofr + (Number(mktCfg.usd_sofr_spread_multiplier) * asw10y) / 100.0;
      const ronEurDiff = Number(mktCfg.ron_eur_base_diff_bps) + Number(mktCfg.ron_cpi_differential_slope_bps_per_pp) * Math.max(0.0, cpi - 3.5);
      const yRon10y = yEur10y + ronEurDiff / 100.0;
      const yRonTbill = Math.max(2.5, yRon10y - Number(mktCfg.ron_tbill_discount_vs_10y_bps) / 100.0);
      const yConc = eurIrs + Number(instCfg.concessional_spread_over_irs_bps) / 100.0;
      const yRetail = yRon10y + Number(instCfg.retail_spread_over_ron_curve_bps) / 100.0;

      const concNeed = (brow.UE_PNRR_LOAN_EXP || 0.0) + (brow.SAFE_LOAN_EXP || 0.0);
      const issConc = Math.min(concNeed, gfn);
      const rem1 = gfn - issConc;
      const retTgt = Math.min(Number(cfgVal(instCfg.retail_baseline_mron, y, 40000.0)), Number(instCfg.retail_hard_cap_mron));
      const issRetail = Math.min(retTgt, rem1);
      const mktRem = rem1 - issRetail;
      const issTbill = mktRem * Number(resShares.DOMESTIC_RON_TBILLS);
      let issBondRon = mktRem * Number(resShares.DOMESTIC_RON_BONDS);
      const issEbEur = mktRem * Number(resShares.EUROBONDS_EUR);
      const issEbUsd = mktRem * Number(resShares.EUROBONDS_USD);
      issBondRon += gfn - (issConc + issRetail + issTbill + issBondRon + issEbEur + issEbUsd);

      const scale = y === 2026 ? postSnap2026 : 1.0;
      const specs = [
        ["CONCESSIONAL_EU_LOANS", "EUR", issConc * scale, yConc],
        ["RETAIL_TEZAUR_FIDELIS", "RON", issRetail * scale, yRetail],
        ["DOMESTIC_RON_TBILLS", "RON", issTbill * scale, yRonTbill],
        ["DOMESTIC_RON_BONDS", "RON", issBondRon * scale, yRon10y],
        ["EUROBONDS_EUR", "EUR", issEbEur * scale, yEur10y],
        ["EUROBONDS_USD", "USD", issEbUsd * scale, yUsd10y]
      ];
      let intCurr = 0.0;
      for (let s = 0; s < specs.length; s++) {
        const sp = specs[s];
        intCurr += sp[2] * (sp[3] / 100.0) * intrayearW;
        if (sp[2] > 0) {
          cohorts.push({
            inst: sp[0],
            issue_year: y,
            maturity_year: y + Number(mats[sp[0]]),
            currency: sp[1],
            principal: sp[2],
            fx_at_issue: eurRon,
            rate_pct: sp[3]
          });
        }
      }
      const dobEndog = intExInt + intExExt + intPrior + intCurr;

      const bankAssets = y === 2026 ? Number(nexusCfg.bank_assets_2026_q3_mron) : bankAssetsPrev * (gdp / gdpPrev);
      bankAssetsPrev = bankAssets;
      p2Transfers = p2Transfers * (1 + mrow.employees_growth_pct / 100.0) * (1 + mrow.gross_wage_growth_pct / 100.0);
      const p2Demand = p2Transfers * p2Share;
      const netDomMkt = (issTbill + issBondRon) - (redExInt * 0.80 + redNewRon);
      if (y >= 2027) {
        banksExP2 = Math.max(0.0, banksExP2 + (netDomMkt - p2Demand) * banksAbsorb);
      }

      const redRon = redExInt + redNewRon;
      const redEur = redExExt * 0.85 + redNewEur;
      const redUsd = redExExt * 0.15 + redNewUsd;
      debtApprox = debtApprox - sold + bufChg;

      out[y] = {
        year: y,
        BUFFER_CHANGE_MRON: bufChg,
        TREASURY_BUFFER_END_MRON: bufferStock,
        BUFFER_MONTHS_GFN: gfn > 0 ? bufferStock / gfn * 12.0 : 12.0,
        REDEMPTIONS_TOTAL_MRON: redTotal,
        GFN_MRON: gfn,
        GFN_PCT_GDP: gfn / gdp * 100.0,
        ISS_CONCESSIONAL_EU_MRON: issConc,
        ISS_RETAIL_MRON: issRetail,
        ISS_DOM_RON_TBILLS_MRON: issTbill,
        ISS_DOM_RON_BONDS_MRON: issBondRon,
        ISS_EUROBONDS_EUR_MRON: issEbEur,
        ISS_EUROBONDS_USD_MRON: issEbUsd,
        ISS_EUROBONDS_TOTAL_MRON: issEbEur + issEbUsd,
        NET_ISS_RON_MRON: (issRetail + issTbill + issBondRon) - redRon,
        NET_ISS_EUR_MRON: (issConc + issEbEur) - redEur,
        NET_ISS_USD_MRON: issEbUsd - redUsd,
        ASW_10Y_EUR_BPS: asw10y,
        CDS_5Y_BPS: cds5y,
        RO_YIELD_EUR_10Y_PCT: yEur10y,
        RO_YIELD_RON_10Y_PCT: yRon10y,
        RO_YIELD_USD_10Y_PCT: yUsd10y,
        DOBANZI_ENDOGENOUS_MRON: dobEndog,
        PILLAR2_NET_DEMAND_MRON: p2Demand,
        BANKS_EX_P2_PCT_ASSETS: banksExP2 / bankAssets * 100.0
      };
    }
    return out;
  }

  function projectDebtDsa(bgcMap, esaMap, finMap, macroMap) {
    const initCfg = BUDGET_MODEL_PARAMS.fin_cfg.initial_debt_and_buffer;
    const histExact = BUDGET_MODEL_PARAMS.fin_cfg.cash_esa_bridge.historical_exact;
    const cs = initCfg.currency_shares_2025;
    let debtPrev = null, debtPctPrev = null, gdpPrev = null, fxPrev = null;
    let dRon = 0.0, dEur = 0.0, dUsd = 0.0;
    const out = {};

    for (let i = 0; i < YEARS_ALL.length; i++) {
      const y = YEARS_ALL[i];
      const gdp = macroMap[y].nominal_gdp_mron;
      const fx = macroMap[y].eur_ron_avg;
      const esaB9 = esaMap[y].ESA_B9_MRON;
      const esaD41 = esaMap[y].ESA_D41_MRON;
      const esaPrim = esaMap[y].ESA_PRIMARY_B9_MRON;
      const sold = bgcMap[y].SOLD;

      let debt, fxReval = 0.0, sfaOther = 0.0;
      if (y < 2026) {
        const hx = cfgVal(histExact, y, null);
        debt = hx ? Number(hx.EDP_GD_MRON) : Number(initCfg.debt_2025_mron);
        dRon = debt * (y === 2025 ? Number(cs.RON) : 0.48);
        dEur = debt * (y === 2025 ? Number(cs.EUR) : 0.42);
        dUsd = debt * (y === 2025 ? Number(cs.USD) : 0.10);
        if (debtPrev !== null) sfaOther = debt - debtPrev + esaB9;
      } else {
        const fr = finMap[y];
        const fxg = fxPrev && fxPrev > 0 ? (fx / fxPrev - 1.0) : 0.0;
        const rEur = dEur * fxg;
        const rUsd = dUsd * fxg;
        fxReval = rEur + rUsd;
        dRon = Math.max(0.0, dRon + fr.NET_ISS_RON_MRON);
        dEur = Math.max(0.0, dEur + rEur + fr.NET_ISS_EUR_MRON);
        dUsd = Math.max(0.0, dUsd + rUsd + fr.NET_ISS_USD_MRON);
        debt = dRon + dEur + dUsd;
        sfaOther = fr.BUFFER_CHANGE_MRON + (esaB9 - sold);
      }

      const debtPct = debt / gdp * 100.0;
      let deltaD = null, pbC = null, snowRg = null, fxC = null, sfaC = null, rEffPct = null, gNomPct = null, rmG = null, decompDiff = 0.0;
      if (debtPrev !== null) {
        const gNom = gdp / gdpPrev - 1.0;
        const rEff = esaD41 / debtPrev;
        deltaD = debtPct - debtPctPrev;
        pbC = -(esaPrim / gdp * 100.0);
        snowRg = ((rEff - gNom) / (1 + gNom)) * debtPctPrev;
        fxC = fxReval / gdp * 100.0;
        sfaC = sfaOther / gdp * 100.0;
        decompDiff = deltaD - (pbC + snowRg + fxC + sfaC);
        rEffPct = rEff * 100.0;
        gNomPct = gNom * 100.0;
        rmG = (rEff - gNom) * 100.0;
      }

      out[y] = {
        year: y,
        EDP_DEBT_MRON: debt,
        EDP_DEBT_PCT_GDP: debtPct,
        DEBT_RON_MRON: dRon,
        DEBT_EUR_MRON: dEur,
        DEBT_USD_MRON: dUsd,
        DEBT_FX_SHARE_PCT: debt > 0 ? (dEur + dUsd) / debt * 100.0 : 0.0,
        DELTA_DEBT_PCT_GDP: deltaD,
        PB_CONTRIB_PP: pbC,
        SNOWBALL_R_MINUS_G_PP: snowRg,
        FX_REVAL_CONTRIB_PP: fxC,
        SFA_CONTRIB_PP: sfaC,
        DEBT_DECOMP_DIFF: decompDiff,
        EFF_INT_RATE_PCT: rEffPct,
        NOM_GDP_GROWTH_PCT: gNomPct,
        R_MINUS_G_PP: rmG
      };
      debtPrev = debt;
      debtPctPrev = debtPct;
      gdpPrev = gdp;
      fxPrev = fx;
    }
    return out;
  }

  function computeStaticDrmDelta(ov, baseRefPanel) {
    const taxKeys = [
      "vat_standard_pp", "vat_reduced_pp", "vat_gap_reduction_pp", "cit_rate_pp", "cit_statutory_level_pp",
      "pit_rate_pp", "pit_statutory_level_pp", "dividend_rate_pp", "dividend_statutory_level_pp",
      "cas_cass_rate_level_pp", "keep_imca_2027", "excise_discretionary_pct", "excise_level_shift_pct",
      "property_nontax_level_pct", "social_contrib_policy_pct", "min_wage_hike_pct"
    ];
    let hasTax = false;
    const taxOv = {};
    for (let i = 0; i < taxKeys.length; i++) {
      const k = taxKeys[i];
      if (Object.prototype.hasOwnProperty.call(ov, k)) {
        taxOv[k] = ov[k];
        hasTax = true;
      }
    }
    if (!hasTax) return {};
    const stat = runBgcProjection(ov.macro_override || null, null, taxOv).bgcMap;
    const deltas = {};
    let prevDiff = 0.0;
    for (let y = 2026; y <= 2031; y++) {
      const revDiff = (stat[y].VEN_FISCALE + stat[y].CONTRIBUTII) - (baseRefPanel[y].VEN_FISCALE + baseRefPanel[y].CONTRIBUTII);
      deltas[y] = revDiff - prevDiff;
      prevDiff = revDiff;
    }
    return deltas;
  }

  function applyMacroFeedback(baseRefPanel, currBgc, baseMacroOv, staticDrmDelta) {
    const mult = BUDGET_MODEL_PARAMS.fin_cfg.macro_fiscal_multipliers;
    const mCapT = Number(mult.capex_and_eu_exp.t), mCapT1 = Number(mult.capex_and_eu_exp.t_plus_1);
    const mCurT = Number(mult.current_expenditure.t), mCurT1 = Number(mult.current_expenditure.t_plus_1);
    const mTaxT = Number(mult.discretionary_tax_rev.t), mTaxT1 = Number(mult.discretionary_tax_rev.t_plus_1);
    const okun = Number(mult.okun_unemployment_slope);
    const phillips = Number(mult.phillips_cpi_slope_from_gap);

    const rawMacro = buildMacroMap(baseMacroOv);
    const outOv = deepClone(baseMacroOv || {});
    let prevGdp = rawMacro[2025].nominal_gdp_mron;
    let prevRawGdp = rawMacro[2025].nominal_gdp_mron;
    let prevOg = rawMacro[2025].output_gap_pct;
    let prevCap = 0.0, prevCur = 0.0, prevTax = 0.0;
    let prevDCap = 0.0, prevDCur = 0.0, prevDTax = 0.0;
    let cumTax = 0.0;

    for (let y = 2026; y <= 2031; y++) {
      const gdpB = baseRefPanel[y].nominal_gdp_mron;
      const capC = currBgc[y].CAPITAL + currBgc[y].UE_TOTAL_EXP;
      const capB = baseRefPanel[y].CAPITAL + baseRefPanel[y].UE_TOTAL_EXP;
      const curC = currBgc[y].PERSONAL + currBgc[y].BUNURI_SERVICII + currBgc[y].SUBVENTII + currBgc[y].ASISTENTA_SOCIALA + currBgc[y].ALTE_TRANSFERURI + currBgc[y].ALTE_CHELTUIELI_NET;
      const curB = baseRefPanel[y].PERSONAL + baseRefPanel[y].BUNURI_SERVICII + baseRefPanel[y].SUBVENTII + baseRefPanel[y].ASISTENTA_SOCIALA + baseRefPanel[y].ALTE_TRANSFERURI + baseRefPanel[y].ALTE_CHELTUIELI_NET;

      const impCap = (capC - capB) / gdpB * 100.0;
      const impCur = (curC - curB) / gdpB * 100.0;
      cumTax += Number(cfgVal(staticDrmDelta, y, 0.0));
      const impTax = cumTax / gdpB * 100.0;

      const dCap = impCap - prevCap;
      const dCur = impCur - prevCur;
      const dTax = impTax - prevTax;

      const effCap = mCapT * dCap + mCapT1 * prevDCap;
      const effCur = mCurT * dCur + mCurT1 * prevDCur;
      const effTax = mTaxT * dTax + mTaxT1 * prevDTax;
      const dReal = effCap + effCur + effTax;

      const rm = rawMacro[y];
      const rawRatio = rm.nominal_gdp_mron / prevRawGdp;
      const newR = rm.real_gdp_growth_pct + dReal;
      let newOg = prevOg + (newR - rm.potential_gdp_growth_pct);
      let ogDelta = newOg - rm.output_gap_pct;
      let newCpi, newDefl, newGdp;
      if (Math.abs(dReal) < 1e-8 && Math.abs(prevGdp - prevRawGdp) < 1e-6) {
        newOg = rm.output_gap_pct;
        ogDelta = 0.0;
        newCpi = rm.cpi_avg_pct;
        newDefl = rm.gdp_deflator_pct;
        newGdp = rm.nominal_gdp_mron;
      } else {
        const dDefl = phillips * ogDelta;
        newCpi = Math.max(0.5, rm.cpi_avg_pct + dDefl);
        newDefl = Math.max(0.5, rm.gdp_deflator_pct + dDefl);
        newGdp = prevGdp * rawRatio * (1 + dReal / 100.0) * (1 + dDefl / 100.0);
      }

      if (!outOv[y]) outOv[y] = {};
      outOv[y].real_gdp_growth_pct = newR;
      outOv[y].gdp_deflator_pct = newDefl;
      outOv[y].cpi_avg_pct = newCpi;
      outOv[y].nominal_gdp_mron = newGdp;
      outOv[y].private_consumption_real_pct = rm.private_consumption_real_pct + (effCur + effTax) / 0.62;
      outOv[y].gfcf_real_pct = rm.gfcf_real_pct + effCap / 0.25;
      outOv[y].output_gap_pct = newOg;
      outOv[y].unemployment_bim_pct = Math.max(2.0, rm.unemployment_bim_pct + okun * ogDelta);

      prevGdp = newGdp;
      prevRawGdp = rm.nominal_gdp_mron;
      prevOg = newOg;
      prevCap = impCap; prevCur = impCur; prevTax = impTax;
      prevDCap = dCap; prevDCur = dCur; prevDTax = dTax;
    }
    return outOv;
  }

  function mergePanel(bgcMap, esaMap, finMap, debtMap) {
    const out = {};
    for (let i = 0; i < YEARS_ALL.length; i++) {
      const y = YEARS_ALL[i];
      out[y] = Object.assign({}, bgcMap[y], esaMap[y], finMap[y] || {}, debtMap[y]);
    }
    return out;
  }

  function runIntegratedSolver(rawOv, enableFeedback, baseRefOpt) {
    const ov = deepClone(rawOv || {});
    const macroRegime = ov.macro_regime && ALLOWED_REGIMES.indexOf(ov.macro_regime) >= 0 ? ov.macro_regime : "cnsp_baseline";
    delete ov.macro_regime;

    if (macroRegime !== "cnsp_baseline") {
      const regOv = MACRO_REGIMES_DATA.regimes[macroRegime].macro_override || {};
      const merged = {};
      const regYears = Object.keys(regOv);
      for (let i = 0; i < regYears.length; i++) {
        merged[Number(regYears[i])] = deepClone(regOv[regYears[i]]);
      }
      if (ov.macro_override) {
        const uYears = Object.keys(ov.macro_override);
        for (let i = 0; i < uYears.length; i++) {
          const yi = Number(uYears[i]);
          merged[yi] = Object.assign(merged[yi] || {}, ov.macro_override[uYears[i]]);
        }
      }
      ov.macro_override = merged;
    }

    const nonTrivial = Object.keys(ov).length > 0;
    let baseRef = baseRefOpt || null;
    if (enableFeedback && nonTrivial && !baseRef) {
      baseRef = runIntegratedSolver({ macro_regime: macroRegime }, false, null).panel;
    }

    const staticDrmDelta = baseRef && nonTrivial ? computeStaticDrmDelta(ov, baseRef) : {};
    const baseMacroOv = ov.macro_override ? deepClone(ov.macro_override) : null;
    let intOv = null;
    let macroOv = baseMacroOv ? deepClone(baseMacroOv) : null;
    let debtPrevMap = null;
    let debtPctMap = null;
    let prevInt = {}, prevDebt = {}, prevGdp = {};

    const omega = 0.65;
    const tol = 1e-3;
    const maxIter = 30;
    let converged = false;
    let iters = 0;
    let maxDiff = Infinity;

    for (let it = 1; it <= maxIter; it++) {
      iters = it;
      const { bgcMap, macroMap } = runBgcProjection(macroOv, intOv, ov);
      const esaMap = computeEsaBridgeAndRules(bgcMap, macroMap, debtPrevMap, staticDrmDelta, ov);
      const finMap = solveFinancingAndInterest(bgcMap, esaMap, macroMap, debtPctMap, ov);
      const debtMap = projectDebtDsa(bgcMap, esaMap, finMap, macroMap);

      const newInt = {}, newDebt = {}, newDebtPct = {}, newDebtPrev = {};
      for (let i = 0; i < YEARS_FCT.length; i++) {
        const y = YEARS_FCT[i];
        newInt[y] = finMap[y].DOBANZI_ENDOGENOUS_MRON;
        newDebt[y] = debtMap[y].EDP_DEBT_MRON;
        newDebtPct[y] = debtMap[y].EDP_DEBT_PCT_GDP;
        newDebtPrev[y] = debtMap[y - 1].EDP_DEBT_MRON;
      }

      let newMacroOv = macroOv;
      const newGdp = {};
      if (enableFeedback && baseRef) {
        newMacroOv = applyMacroFeedback(baseRef, bgcMap, baseMacroOv, staticDrmDelta);
        for (let i = 0; i < YEARS_FCT.length; i++) {
          const y = YEARS_FCT[i];
          if (newMacroOv[y] && newMacroOv[y].nominal_gdp_mron !== undefined) newGdp[y] = newMacroOv[y].nominal_gdp_mron;
        }
      } else {
        for (let i = 0; i < YEARS_FCT.length; i++) newGdp[YEARS_FCT[i]] = macroMap[YEARS_FCT[i]].nominal_gdp_mron;
      }

      if (it > 1) {
        let md = 0.0;
        for (let i = 0; i < YEARS_FCT.length; i++) {
          const y = YEARS_FCT[i];
          md = Math.max(md, Math.abs(newInt[y] - prevInt[y]), Math.abs(newDebt[y] - prevDebt[y]));
          if (newGdp[y] !== undefined && prevGdp[y] !== undefined) {
            md = Math.max(md, Math.abs(newGdp[y] - prevGdp[y]));
          }
        }
        maxDiff = md;
        if (md < tol) {
          converged = true;
          intOv = newInt;
          macroOv = newMacroOv;
          debtPctMap = newDebtPct;
          debtPrevMap = newDebtPrev;
          break;
        }
      }

      if (!intOv) {
        intOv = Object.assign({}, newInt);
      } else {
        const nextInt = {};
        for (let i = 0; i < YEARS_FCT.length; i++) {
          const y = YEARS_FCT[i];
          nextInt[y] = omega * newInt[y] + (1 - omega) * intOv[y];
        }
        intOv = nextInt;
      }

      if (enableFeedback && baseRef && newMacroOv) {
        if (!macroOv) {
          macroOv = deepClone(newMacroOv);
        } else {
          for (let i = 0; i < YEARS_FCT.length; i++) {
            const y = YEARS_FCT[i];
            if (!macroOv[y]) macroOv[y] = {};
            const keys = Object.keys(newMacroOv[y] || {});
            for (let k = 0; k < keys.length; k++) {
              const mk = keys[k];
              const oldV = macroOv[y][mk] !== undefined ? macroOv[y][mk] : newMacroOv[y][mk];
              macroOv[y][mk] = omega * newMacroOv[y][mk] + (1 - omega) * oldV;
            }
          }
        }
      }

      debtPctMap = newDebtPct;
      debtPrevMap = newDebtPrev;
      prevInt = newInt;
      prevDebt = newDebt;
      prevGdp = newGdp;
    }

    const finRes = runBgcProjection(macroOv, intOv, ov);
    const esaF = computeEsaBridgeAndRules(finRes.bgcMap, finRes.macroMap, debtPrevMap, staticDrmDelta, ov);
    const finF = solveFinancingAndInterest(finRes.bgcMap, esaF, finRes.macroMap, debtPctMap, ov);
    const debtF = projectDebtDsa(finRes.bgcMap, esaF, finF, finRes.macroMap);

    return {
      panel: mergePanel(finRes.bgcMap, esaF, finF, debtF),
      converged: converged,
      iterations: iters,
      maxDiff: maxDiff
    };
  }

  function buildMonthlyPath2026_2027(panel) {
    const seas = BUDGET_MODEL_PARAMS.cal_cfg.seasonality_2022_2025;
    const obs2026 = BUDGET_MODEL_PARAMS.obs_monthly_2026 || [];
    const obsLookup = {};
    for (let i = 0; i < obs2026.length; i++) obsLookup[obs2026[i].Luna] = obs2026[i];

    const weights = {};
    const coreAll = CORE_REV_COLS.concat(CORE_EXP_COLS);
    for (let i = 0; i < coreAll.length; i++) {
      const c = coreAll[i];
      const w = seas[c].monthly_weights;
      const sum = w.reduce(function (a, b) { return a + b; }, 0);
      weights[c] = w.map(function (v) { return v / sum; });
    }
    weights.REV_OTHER = BUDGET_MODEL_PARAMS.rev_other_weights;
    weights.EXP_OTHER = BUDGET_MODEL_PARAMS.exp_other_weights;
    const allCols = coreAll.concat(["REV_OTHER", "EXP_OTHER"]);

    const rows = [];
    for (let yrIdx = 0; yrIdx < 2; yrIdx++) {
      const year = yrIdx === 0 ? 2026 : 2027;
      const a = panel[year];
      const targets = {};
      for (let i = 0; i < coreAll.length; i++) targets[coreAll[i]] = a[coreAll[i]];
      targets.REV_OTHER = a.VENITURI - CORE_REV_COLS.reduce(function (s, c) { return s + a[c]; }, 0);
      targets.EXP_OTHER = a.CHELTUIELI - CORE_EXP_COLS.reduce(function (s, c) { return s + a[c]; }, 0);

      if (year === 2026) {
        const ytd = {};
        const remMonths = [];
        for (let i = 0; i < allCols.length; i++) ytd[allCols[i]] = 0.0;
        for (let m = 1; m <= 12; m++) {
          const ms = "2026-" + (m < 10 ? "0" : "") + m;
          if (obsLookup[ms]) {
            const o = obsLookup[ms];
            for (let i = 0; i < coreAll.length; i++) ytd[coreAll[i]] += Number(o[coreAll[i]]);
            ytd.REV_OTHER += Number(o.VENITURI) - CORE_REV_COLS.reduce(function (s, c) { return s + Number(o[c]); }, 0);
            ytd.EXP_OTHER += Number(o.CHELTUIELI) - CORE_EXP_COLS.reduce(function (s, c) { return s + Number(o[c]); }, 0);
          } else {
            remMonths.push(m);
          }
        }
        for (let m = 1; m <= 12; m++) {
          const ms = "2026-" + (m < 10 ? "0" : "") + m;
          const r = { Luna: ms, year: 2026, month: m, is_observed: Boolean(obsLookup[ms]) };
          if (obsLookup[ms]) {
            const o = obsLookup[ms];
            for (let i = 0; i < coreAll.length; i++) r[coreAll[i]] = Number(o[coreAll[i]]);
            r.REV_OTHER = Number(o.VENITURI) - CORE_REV_COLS.reduce(function (s, c) { return s + Number(o[c]); }, 0);
            r.EXP_OTHER = Number(o.CHELTUIELI) - CORE_EXP_COLS.reduce(function (s, c) { return s + Number(o[c]); }, 0);
          } else {
            for (let i = 0; i < allCols.length; i++) {
              const c = allCols[i];
              const wSumRem = remMonths.reduce(function (s, rm) { return s + weights[c][rm - 1]; }, 0);
              r[c] = (targets[c] - ytd[c]) * (weights[c][m - 1] / wSumRem);
            }
          }
          r.VENITURI = CORE_REV_COLS.reduce(function (s, c) { return s + r[c]; }, 0) + r.REV_OTHER;
          r.CHELTUIELI = CORE_EXP_COLS.reduce(function (s, c) { return s + r[c]; }, 0) + r.EXP_OTHER;
          r.SOLD = r.VENITURI - r.CHELTUIELI;
          rows.push(r);
        }
      } else {
        for (let m = 1; m <= 12; m++) {
          const ms = "2027-" + (m < 10 ? "0" : "") + m;
          const r = { Luna: ms, year: 2027, month: m, is_observed: false };
          for (let i = 0; i < allCols.length; i++) {
            const c = allCols[i];
            r[c] = targets[c] * weights[c][m - 1];
          }
          r.VENITURI = CORE_REV_COLS.reduce(function (s, c) { return s + r[c]; }, 0) + r.REV_OTHER;
          r.CHELTUIELI = CORE_EXP_COLS.reduce(function (s, c) { return s + r[c]; }, 0) + r.EXP_OTHER;
          r.SOLD = r.VENITURI - r.CHELTUIELI;
          rows.push(r);
        }
      }
    }
    return rows;
  }

  function runParitySelfCheck() {
    if (typeof PYTHON_SOLVER_BENCHMARKS === "undefined") return;
    let maxErr = 0.0;
    let allOk = true;
    const keys = Object.keys(PYTHON_SOLVER_BENCHMARKS);
    for (let i = 0; i < keys.length; i++) {
      const bm = PYTHON_SOLVER_BENCHMARKS[keys[i]];
      const res = runIntegratedSolver(bm.overrides, bm.enable_feedback !== false, null);
      for (let yi = 0; yi < YEARS_FCT.length; yi++) {
        const y = YEARS_FCT[yi];
        const expected = bm.years[String(y)];
        const actual = res.panel[y];
        const cols = ["VENITURI", "CHELTUIELI", "SOLD", "ESA_B9_MRON", "DOBANZI", "GFN_MRON", "EDP_DEBT_MRON"];
        for (let ci = 0; ci < cols.length; ci++) {
          const diff = Math.abs(actual[cols[ci]] - Number(expected[cols[ci]]));
          if (diff > maxErr) maxErr = diff;
        }
      }
      if (!res.converged) allOk = false;
    }
    parityReport = { ok: allOk && maxErr < 0.05, maxErrMron: maxErr };
  }

  /* =========================================================================
     UI HELPERS, SAFE DOM BUILDERS, CHARTS & TABLES
     ========================================================================= */

  function fmtNum(v, dec) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    return v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }

  function fmtSigned(v, dec, suffix) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    return (v >= 0 ? "+" : "") + v.toFixed(dec) + (suffix || "");
  }

  function readControls() {
    const regRaw = byId("selMacroRegime").value;
    const regime = ALLOWED_REGIMES.indexOf(regRaw) >= 0 ? regRaw : "cnsp_baseline";
    const startRaw = parseInt(byId("selStartYear").value, 10);
    const startYear = ALLOWED_START_YEARS.indexOf(startRaw) >= 0 ? startRaw : 2027;
    const pModeRaw = byId("selPensionMode").value;
    const pensionMode = ALLOWED_PENSION_MODES.indexOf(pModeRaw) >= 0 ? pModeRaw : "capped_pbsntm";

    return {
      macroRegime: regime,
      startYear: startYear,
      enableFeedback: Boolean(byId("chkMacroFeedback").checked),
      vatStd: clampNum(byId("slVatStd").value, -3, 4, 0),
      vatRed: clampNum(byId("slVatRed").value, -6, 5, 0),
      vatGap: clampNum(byId("slVatGap").value, -1, 2, 0),
      excise: clampNum(byId("slExcise").value, -10, 20, 0),
      minWage: clampNum(byId("slMinWage").value, -5, 25, 0),
      pit: clampNum(byId("slPit").value, -3, 6, 0),
      casCass: clampNum(byId("slCasCass").value, -5, 5, 0),
      cit: clampNum(byId("slCit").value, -4, 6, 0),
      keepImca: Boolean(byId("chkKeepImca").checked),
      divTax: clampNum(byId("slDivTax").value, -6, 4, 0),
      propNontax: clampNum(byId("slPropNontax").value, -15, 40, 0),
      pensionMode: pensionMode,
      vprDelta: clampNum(byId("slVprDelta").value, -4, 6, 0),
      otherSocial: clampNum(byId("slOtherSocial").value, -15, 25, 0),
      pubWage: clampNum(byId("slPubWage").value, -4, 5, 0),
      pubEmp: clampNum(byId("slPubEmp").value, -3, 2, 0),
      bsSub: clampNum(byId("slBsSub").value, -15, 15, 0),
      capex: clampNum(byId("slCapex").value, -20, 30, 0),
      euAbsorb: clampNum(byId("slEuAbsorb").value, -30, 20, 0)
    };
  }

  function makeYearDict(startYear, endYear, value) {
    const d = {};
    for (let y = startYear; y <= endYear; y++) d[y] = value;
    return d;
  }

  function buildOverridesFromControls(c) {
    const ov = { macro_regime: c.macroRegime };
    const sy = c.startYear;
    if (c.vatStd !== 0) ov.vat_standard_pp = makeYearDict(sy, 2031, c.vatStd);
    if (c.vatRed !== 0) ov.vat_reduced_pp = makeYearDict(sy, 2031, c.vatRed);
    if (c.vatGap !== 0) ov.vat_gap_reduction_pp = makeYearDict(sy, Math.min(2031, sy + 2), c.vatGap);
    if (c.excise !== 0) ov.excise_level_shift_pct = makeYearDict(sy, 2031, c.excise);
    if (c.minWage !== 0) {
      ov.min_wage_hike_pct = {};
      ov.min_wage_hike_pct[sy] = c.minWage;
    }
    if (c.pit !== 0) ov.pit_statutory_level_pp = makeYearDict(sy, 2031, c.pit);
    if (c.casCass !== 0) ov.cas_cass_rate_level_pp = makeYearDict(sy, 2031, c.casCass);
    if (c.cit !== 0) ov.cit_statutory_level_pp = makeYearDict(sy, 2031, c.cit);
    if (c.keepImca) ov.keep_imca_2027 = true;
    if (c.divTax !== 0) ov.dividend_statutory_level_pp = makeYearDict(sy, 2031, c.divTax);
    if (c.propNontax !== 0) ov.property_nontax_level_pct = makeYearDict(sy, 2031, c.propNontax);
    if (c.pensionMode !== "capped_pbsntm") ov.pension_mode = c.pensionMode;
    if (c.vprDelta !== 0) ov.vpr_delta_pp = makeYearDict(sy, 2031, c.vprDelta);
    if (c.otherSocial !== 0) ov.other_social_level_pct = makeYearDict(sy, 2031, c.otherSocial);
    if (c.pubWage !== 0) ov.public_wage_delta_pp = makeYearDict(sy, 2031, c.pubWage);
    if (c.pubEmp !== 0) ov.public_emp_delta_pp = makeYearDict(sy, 2031, c.pubEmp);
    if (c.bsSub !== 0) ov.bunuri_subventii_level_pct = makeYearDict(sy, 2031, c.bsSub);
    if (c.capex !== 0) ov.capital_level_pct = makeYearDict(sy, 2031, c.capex);
    if (c.euAbsorb !== 0) {
      const m = 1.0 + c.euAbsorb / 100.0;
      ov.eu_cohesion_mult = makeYearDict(sy, 2031, m);
      ov.pnrr_grant_mult = makeYearDict(sy, 2031, m);
      ov.pnrr_loan_mult = makeYearDict(sy, 2031, m);
    }
    return ov;
  }

  function setLabelBadge(id, text, isModified) {
    const el = byId(id);
    if (!el) return;
    el.textContent = text;
    el.classList.toggle("active-mod", Boolean(isModified));
  }

  function updateControlBadges(c) {
    const baseMw = 4325;
    const newMw = Math.round(baseMw * (1 + c.minWage / 100.0));
    setLabelBadge("lblVatStd", fmtSigned(c.vatStd, 1, " pp") + " (" + (21 + c.vatStd).toFixed(1) + "%)", c.vatStd !== 0);
    setLabelBadge("lblVatRed", fmtSigned(c.vatRed, 1, " pp") + " (" + (11 + c.vatRed).toFixed(1) + "%)", c.vatRed !== 0);
    setLabelBadge("lblVatGap", fmtSigned(c.vatGap, 1, " pp/an"), c.vatGap !== 0);
    setLabelBadge("lblExcise", fmtSigned(c.excise, 1, "%"), c.excise !== 0);
    setLabelBadge("lblMinWage", fmtSigned(c.minWage, 0, "%") + " (" + newMw.toLocaleString("en-US") + " RON)", c.minWage !== 0);
    setLabelBadge("lblPit", fmtSigned(c.pit, 1, " pp") + " (" + (10 + c.pit).toFixed(1) + "%)", c.pit !== 0);
    setLabelBadge("lblCasCass", fmtSigned(c.casCass, 1, " pp") + " (" + (35 + c.casCass).toFixed(1) + "%)", c.casCass !== 0);
    setLabelBadge("lblCit", fmtSigned(c.cit, 1, " pp") + " (" + (16 + c.cit).toFixed(1) + "%)", c.cit !== 0);
    setLabelBadge("lblDivTax", fmtSigned(c.divTax, 1, " pp") + " (" + (16 + c.divTax).toFixed(1) + "%)", c.divTax !== 0);
    setLabelBadge("lblPropNontax", fmtSigned(c.propNontax, 1, "%"), c.propNontax !== 0);
    setLabelBadge("lblVprDelta", fmtSigned(c.vprDelta, 2, " pp/an"), c.vprDelta !== 0);
    setLabelBadge("lblOtherSocial", fmtSigned(c.otherSocial, 1, "%"), c.otherSocial !== 0);
    setLabelBadge("lblPubWage", fmtSigned(c.pubWage, 2, " pp/an"), c.pubWage !== 0);
    setLabelBadge("lblPubEmp", fmtSigned(c.pubEmp, 2, " pp/an"), c.pubEmp !== 0);
    setLabelBadge("lblBsSub", fmtSigned(c.bsSub, 1, "%"), c.bsSub !== 0);
    setLabelBadge("lblCapex", fmtSigned(c.capex, 1, "%"), c.capex !== 0);
    setLabelBadge("lblEuAbsorb", fmtSigned(c.euAbsorb, 1, "%"), c.euAbsorb !== 0);
  }

  function renderMacroCharts(regimeId) {
    if (typeof Plotly === "undefined" || typeof MACRO_REGIMES_DATA === "undefined") return;
    const en = currentLang === "en";
    const gdpD = MACRO_REGIMES_DATA.ro_gdp;
    const inflD = MACRO_REGIMES_DATA.ro_infl;

    // 1. RO-GDP Quarterly fan chart & scenarios
    const histKeys = Object.keys(gdpD.historical_tail_qoq).sort();
    const histVals = histKeys.map(function (k) { return gdpD.historical_tail_qoq[k]; });
    const fq = gdpD.quarterly_forecast;
    const fqKeys = fq.map(function (r) { return r.quarter; });
    const lastHK = histKeys[histKeys.length - 1];
    const lastHV = histVals[histVals.length - 1];
    const bridgeX = [lastHK].concat(fqKeys);
    const ensY = [lastHV].concat(fq.map(function (r) { return r.Ensemble_Final; }));
    const advY = [lastHV].concat(fq.map(function (r) { return r.Adverse_EA20; }));
    const favY = [lastHV].concat(fq.map(function (r) { return r.Favorable_EA20; }));
    const p10Y = fq.map(function (r) { return r.BVAR_P10; });
    const p90Y = fq.map(function (r) { return r.BVAR_P90; });

    const allOrderedQ = histKeys.concat(fqKeys);
    Plotly.react(byId("fig_macro_gdp_qoq"), [
      { x: fqKeys, y: p90Y, mode: "lines", line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
      { x: fqKeys, y: p10Y, mode: "lines", line: { width: 0 }, fill: "tonexty", fillcolor: "rgba(30,91,136,0.14)", name: "BVAR P10–P90" },
      { x: histKeys, y: histVals, mode: "lines+markers", name: en ? "Actual QoQ" : "Realizat QoQ", line: { color: "#0B1F33", width: 2.5 } },
      { x: bridgeX, y: ensY, mode: "lines+markers", name: "Ensemble Final", line: { color: "#1E5B88", width: 3 } },
      { x: bridgeX, y: favY, mode: "lines", name: "Favorable EA20", line: { color: "#16A34A", width: 2, dash: "dash" } },
      { x: bridgeX, y: advY, mode: "lines", name: "Adverse EA20", line: { color: "#DC2626", width: 2, dash: "dash" } }
    ], {
      title: { text: en ? "RO-GDP: Quarterly Real GDP Growth (QoQ %, SA)" : "RO-GDP: Creștere PIB Trimestrial Real (QoQ %, ajustat sezonier)", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 44, r: 18, b: 92, l: 48 },
      xaxis: { categoryorder: "array", categoryarray: allOrderedQ, tickangle: -35, tickfont: { size: 9.5 } },
      yaxis: { title: "QoQ %", zeroline: true, zerolinecolor: "#94A3B8" },
      legend: { orientation: "h", y: -0.32, x: 0.5, xanchor: "center", font: { size: 10.5 } },
      height: 345,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // 2. RO-GDP MinT Expenditure & GVA Components (2026-Q4)
    const expMap = gdpD.mint_reconciliation.reconciled_pp_contributions;
    const gvaMap = gdpD.gva_components_q4;
    const lbls = [
      en ? "HH Consumption (pp)" : "Consum Privat (pp)",
      en ? "Gov Consumption (pp)" : "Consum Public (pp)",
      en ? "GFCF Investment (pp)" : "FBCF Investiții (pp)",
      en ? "Exports (pp)" : "Exporturi (pp)",
      en ? "Imports (pp)" : "Importuri (pp)",
      en ? "GVA Industry (%)" : "VAB Industrie (%)",
      en ? "GVA Construction (%)" : "VAB Construcții (%)",
      en ? "GVA Trade (%)" : "VAB Comerț (%)",
      en ? "GVA ITC (%)" : "VAB IT&C (%)",
      en ? "GVA Agri (%)" : "VAB Agricultură (%)"
    ];
    const vals = [
      expMap.RO_HH_CONS_QOQ, expMap.RO_GOV_CONS_QOQ, expMap.RO_GFCF_QOQ, expMap.RO_EXP_QOQ, expMap.RO_IMP_QOQ,
      gvaMap.RO_GVA_IND_QOQ, gvaMap.RO_GVA_CONSTR_QOQ, gvaMap.RO_GVA_TRADE_QOQ, gvaMap.RO_GVA_ITC_QOQ, gvaMap.RO_GVA_AGRI_QOQ
    ];
    const colors = vals.map(function (v, idx) {
      if (idx < 5) return v >= 0 ? "#1E5B88" : "#C62828";
      return v >= 0 ? "#2E7D32" : "#D97706";
    });
    Plotly.react(byId("fig_macro_gdp_comp"), [{
      type: "bar",
      x: lbls,
      y: vals,
      marker: { color: colors },
      text: vals.map(function (v) { return fmtSigned(v, 2, ""); }),
      textposition: "outside"
    }], {
      title: { text: (en ? "RO-GDP MinT Expenditure (pp) & GVA Sectors (%) — " : "RO-GDP Componente MinT (pp) & VAB Sectoare (%) — ") + gdpD.forecast_quarter, font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 44, r: 22, b: 108, l: 78 },
      yaxis: { zeroline: true, zerolinecolor: "#94A3B8", range: [-1.75, 2.35] },
      xaxis: { tickangle: -28, tickfont: { size: 9.8 } },
      height: 345,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // 3. RO-INFL Monthly Scenario Curves (24M)
    const pInfl = inflD.periods;
    const scMap = {
      cnsp_baseline: "baseline",
      internal_models_baseline: "baseline",
      internal_models_adverse: "adverse_energy",
      internal_models_favorable: "disinflation_fast"
    };
    const activeSc = scMap[regimeId] || "baseline";
    const scD = inflD.scenarios[activeSc];
    Plotly.react(byId("fig_macro_infl_paths"), [
      { x: pInfl, y: scD.IPC_TOTAL_INDEX.yoy, mode: "lines+markers", name: "IPC Total YoY", line: { color: "#0B1F33", width: 2.8 } },
      { x: pInfl, y: scD.IPC_TOTAL_INDEX.a12, mode: "lines", name: "IPC Mediu A12", line: { color: "#C59B27", width: 2.2, dash: "dot" } },
      { x: pInfl, y: scD.CORE2_AJUSTAT_INDEX.yoy, mode: "lines", name: "CORE2 Ajustat YoY", line: { color: "#1E5B88", width: 2.2 } },
      { x: pInfl, y: scD.CORE_SERV_INDEX.yoy, mode: "lines", name: "CORE Servicii YoY", line: { color: "#C62828", width: 2, dash: "dash" } },
      { x: pInfl, y: scD.RO_HICP_INDEX.yoy, mode: "lines", name: "IAPC (HICP) YoY", line: { color: "#2E7D32", width: 2, dash: "dashdot" } }
    ], {
      title: { text: (en ? "RO-INFL 24M Forecast (" : "RO-INFL Prognoză 24 luni (") + activeSc + ")", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 44, r: 18, b: 84, l: 48 },
      yaxis: { title: "%" },
      xaxis: { tickangle: -30, tickfont: { size: 9.5 } },
      legend: { orientation: "h", y: -0.32, x: 0.5, xanchor: "center", font: { size: 10.5 } },
      height: 340,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // 4. RO-INFL 8 BNR Component Contributions (Stacked Bar)
    const comp = inflD.components;
    const compPalette = ["#0F2942", "#1E5B88", "#38BDF8", "#16A34A", "#D97706", "#C62828", "#7C3AED", "#64748B"];
    const compPretty = {
      CORE_FOOD_PROC: en ? "Processed Food" : "Alimente procesate",
      CORE_NEIG: en ? "Non-food CORE" : "Bunuri nealimentare",
      CORE_SERV: en ? "CORE Services" : "Servicii CORE",
      EXOG_LFO: en ? "Volatile Food (LFO)" : "LFO (Volatile)",
      EXOG_FUELS: en ? "Fuels" : "Combustibili",
      EXOG_ENERGY: en ? "Electricity & Gas" : "Energie & gaze",
      EXOG_ADMIN: en ? "Administered" : "Administrate",
      EXOG_TOB_ALC: en ? "Tobacco & Alcohol" : "Tutun & alcool"
    };
    const compTraces = comp.codes.map(function (code, idx) {
      const meta = comp.meta[code];
      const lbl = compPretty[code] || meta.label;
      return {
        type: "bar",
        name: lbl + " (" + meta.weight_pct.toFixed(1) + "%)",
        x: comp.periods,
        y: comp.contrib_yoy_pp[code],
        marker: { color: compPalette[idx % compPalette.length] }
      };
    });
    Plotly.react(byId("fig_macro_infl_comp"), compTraces, {
      barmode: "relative",
      title: { text: en ? "RO-INFL: 8 BNR Component YoY Contributions (pp)" : "RO-INFL: Contribuții IPC YoY pe Cele 8 Componente BNR (pp)", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 44, r: 18, b: 102, l: 48 },
      yaxis: { title: "pp YoY" },
      xaxis: { tickangle: -30, tickfont: { size: 9.5 } },
      legend: { orientation: "h", y: -0.36, x: 0.5, xanchor: "center", font: { size: 9.5 } },
      height: 340,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // Macro comparative annual table
    const tbody = byId("macroTableBody");
    tbody.replaceChildren();
    const activeAnn = MACRO_REGIMES_DATA.regimes[regimeId].annual;
    const cnspAnn = MACRO_REGIMES_DATA.regimes.cnsp_baseline.annual;
    const mRows = [
      ["real_gdp_growth_pct", en ? "Real GDP Growth (%)" : "Creștere PIB Real (%)", 2],
      ["private_consumption_real_pct", en ? "Private Consumption (%)" : "Consum Privat Real (%)", 2],
      ["gfcf_real_pct", en ? "GFCF Investment (%)" : "Investiții FBCF Real (%)", 2],
      ["gov_consumption_real_pct", en ? "Gov Consumption (%)" : "Consum Public Real (%)", 2],
      ["cpi_avg_pct", en ? "CPI Avg / A12 (%)" : "Inflație Medie IPC / A12 (%)", 2],
      ["cpi_eop_pct", en ? "CPI EoP Dec/Dec (%)" : "Inflație Dec/Dec IPC (%)", 2],
      ["core2_avg_pct", en ? "CORE2 Adjusted Avg (%)" : "CORE2 Ajustat Mediu (%)", 2],
      ["core_serv_avg_pct", en ? "CORE Services Avg (%)" : "CORE Servicii Mediu (%)", 2],
      ["hicp_avg_pct", en ? "HICP (IAPC) Avg (%)" : "Inflație IAPC (HICP) Mediu (%)", 2],
      ["gross_wage_growth_pct", en ? "Gross Wage Growth (%)" : "Ritm Salariu Mediu Brut (%)", 2],
      ["employees_growth_pct", en ? "Employees Growth (%)" : "Ritm Număr Salariați (%)", 2],
      ["eur_ron_avg", en ? "EUR/RON Avg Rate" : "Curs Mediu EUR/RON", 2],
      ["nominal_gdp_mron", en ? "Nominal GDP (bn RON)" : "PIB Nominal (mld. RON)", 1]
    ];
    for (let r = 0; r < mRows.length; r++) {
      const key = mRows[r][0], lbl = mRows[r][1], dec = mRows[r][2];
      const tr = document.createElement("tr");
      const td0 = document.createElement("td");
      td0.textContent = lbl;
      tr.appendChild(td0);
      for (let yi = 0; yi < YEARS_ALL.length; yi++) {
        const ys = String(YEARS_ALL[yi]);
        let v = Number(activeAnn[ys][key]);
        let bv = Number(cnspAnn[ys][key]);
        if (key === "nominal_gdp_mron") { v /= 1000.0; bv /= 1000.0; }
        const td = document.createElement("td");
        td.textContent = fmtNum(v, dec);
        if (regimeId !== "cnsp_baseline" && YEARS_ALL[yi] >= 2026 && Math.abs(v - bv) >= 0.01) {
          td.title = "CNSP: " + fmtNum(bv, dec) + " (Δ " + fmtSigned(v - bv, dec, "") + ")";
          td.className = key === "nominal_gdp_mron" || key === "real_gdp_growth_pct"
            ? (v > bv ? "pos-delta" : "neg-delta")
            : "";
        }
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  function updateKpiCards(base, sim) {
    const en = currentLang === "en";
    const s27 = sim[2027], s31 = sim[2031], b31 = base[2031];

    function setCard(valId, subId, delId, valTxt, subTxt, delTxt, cls) {
      byId(valId).textContent = valTxt;
      byId(subId).textContent = subTxt;
      const d = byId(delId);
      d.textContent = delTxt;
      d.className = "delta" + (cls ? " " + cls : "");
    }

    const dDebt = s31.EDP_DEBT_PCT_GDP - b31.EDP_DEBT_PCT_GDP;
    const dEsa = s31.ESA_B9_PCT_GDP - b31.ESA_B9_PCT_GDP;
    const dRev = (s31.VENITURI - b31.VENITURI) / 1000.0;
    const dExp = (s31.CHELTUIELI - b31.CHELTUIELI) / 1000.0;
    const dSoc = (s31.ASISTENTA_SOCIALA - b31.ASISTENTA_SOCIALA) / 1000.0;
    const dDob = (s31.DOBANZI - b31.DOBANZI) / 1000.0;
    const dGdp = s31.real_gdp_growth_pct - b31.real_gdp_growth_pct;

    setCard("kpiGdpVal", "kpiGdpSub", "kpiGdpDel",
      fmtNum(s27.nominal_gdp_mron / 1000.0, 1) + " / " + fmtNum(s31.nominal_gdp_mron / 1000.0, 1) + (en ? " bn" : " mld."),
      (en ? "Real 2027: " : "Real 2027: ") + fmtSigned(s27.real_gdp_growth_pct, 2, "%") + " | CPI: " + fmtNum(s27.cpi_avg_pct, 2) + "%",
      "Δ 2031 real: " + fmtSigned(dGdp, 2, " pp"),
      Math.abs(dGdp) < 0.01 ? "" : (dGdp > 0 ? "good" : "bad")
    );
    setCard("kpiRevVal", "kpiRevSub", "kpiRevDel",
      fmtNum(s31.VENITURI / 1000.0, 1) + (en ? " bn (" : " mld. (") + fmtNum(s31.VENITURI_PCT_GDP, 1) + "%)",
      "2027: " + fmtNum(s27.VENITURI / 1000.0, 1) + (en ? " bn (" : " mld. (") + fmtNum(s27.VENITURI_PCT_GDP, 1) + "% PIB)",
      "Δ 2031: " + fmtSigned(dRev, 1, en ? " bn RON" : " mld. RON"),
      Math.abs(dRev) < 0.05 ? "" : (dRev > 0 ? "good" : "bad")
    );
    setCard("kpiExpVal", "kpiExpSub", "kpiExpDel",
      fmtNum(s31.CHELTUIELI / 1000.0, 1) + (en ? " bn (" : " mld. (") + fmtNum(s31.CHELTUIELI_PCT_GDP, 1) + "%)",
      "2027: " + fmtNum(s27.CHELTUIELI / 1000.0, 1) + (en ? " bn (" : " mld. (") + fmtNum(s27.CHELTUIELI_PCT_GDP, 1) + "% PIB)",
      "Δ 2031: " + fmtSigned(dExp, 1, en ? " bn RON" : " mld. RON"),
      Math.abs(dExp) < 0.05 ? "" : (dExp < 0 ? "good" : "bad")
    );
    setCard("kpiEsaVal", "kpiEsaSub", "kpiEsaDel",
      "ESA " + fmtNum(s31.ESA_B9_PCT_GDP, 2) + "% | Cash " + fmtNum(s31.SOLD_PCT_GDP, 2) + "%",
      "2027: ESA " + fmtNum(s27.ESA_B9_PCT_GDP, 2) + "% | Cash " + fmtNum(s27.SOLD_PCT_GDP, 2) + "%",
      "Δ ESA 2031: " + fmtSigned(dEsa, 2, " pp PIB"),
      Math.abs(dEsa) < 0.01 ? "" : (dEsa > 0 ? "good" : "bad")
    );
    setCard("kpiSocVal", "kpiSocSub", "kpiSocDel",
      fmtNum(s31.ASISTENTA_SOCIALA / 1000.0, 1) + (en ? " bn (" : " mld. (") + fmtNum(s31.ASISTENTA_SOCIALA / s31.nominal_gdp_mron * 100, 1) + "%)",
      (en ? "Pensions 2031: " : "Pensii 2031: ") + fmtNum(s31.PENSII_TOTAL / 1000.0, 1) + " | " + (en ? "Other: " : "Alte: ") + fmtNum(s31.ALTE_PRESTATII_SOCIALE / 1000.0, 1),
      "Δ 2031: " + fmtSigned(dSoc, 1, en ? " bn RON" : " mld. RON"),
      Math.abs(dSoc) < 0.05 ? "" : (dSoc < 0 ? "good" : "bad")
    );
    setCard("kpiDebtVal", "kpiDebtSub", "kpiDebtDel",
      fmtNum(s31.EDP_DEBT_PCT_GDP, 2) + "% PIB",
      fmtNum(s31.EDP_DEBT_MRON / 1000.0, 1) + (en ? " bn RON" : " mld. RON") + " | ASW: " + fmtNum(s31.ASW_10Y_EUR_BPS, 0) + " bps",
      "Δ 2031: " + fmtSigned(dDebt, 2, " pp PIB"),
      Math.abs(dDebt) < 0.01 ? "" : (dDebt < 0 ? "good" : "bad")
    );
    setCard("kpiGfnVal", "kpiGfnSub", "kpiGfnDel",
      "GFN " + fmtNum(s31.GFN_PCT_GDP, 2) + "% | " + fmtNum(s31.DOBANZI / 1000.0, 1) + (en ? " bn" : " mld."),
      "2027 GFN: " + fmtNum(s27.GFN_PCT_GDP, 2) + "% | " + (en ? "RON 10Y: " : "RON 10Y: ") + fmtNum(s31.RO_YIELD_RON_10Y_PCT, 2) + "%",
      (en ? "Δ Int 2031: " : "Δ Dob. 2031: ") + fmtSigned(dDob, 1, en ? " bn RON" : " mld. RON"),
      Math.abs(dDob) < 0.05 ? "" : (dDob < 0 ? "good" : "bad")
    );
    const breach = s31.FLAG_CTRL_ACCT_CUMUL_BREACH || s31.FLAG_CTRL_ACCT_ANNUAL_BREACH;
    setCard("kpiRuleVal", "kpiRuleSub", "kpiRuleDel",
      breach ? (en ? "BREACH RISK" : "DEPĂȘIRE PRAG") : (en ? "COMPLIANT" : "CONFORM EDP"),
      (en ? "Cum. dev. 2031: " : "Dev. cumul. 2031: ") + fmtSigned(s31.CUMUL_DEV_EDP_PCT_GDP, 2, " pp PIB"),
      (en ? "2027 Net Exp: " : "Ritm net 2027: ") + fmtSigned(s27.NET_EXP_GROWTH_PCT, 2, "%") + " vs " + fmtNum(s27.CEILING_EDP_PCT, 1) + "%",
      breach ? "bad" : "good"
    );
  }

  function renderSimCharts(base, sim) {
    if (typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const ys = YEARS_ALL;

    // 1. ESA & Cash Balances
    Plotly.react(byId("fig_sim_balances"), [
      { x: ys, y: ys.map(function (y) { return base[y].ESA_B9_PCT_GDP; }), mode: "lines+markers", name: en ? "ESA Baseline (CNSP)" : "ESA Baseline (CNSP)", line: { color: "#64748B", width: 2, dash: "dot" } },
      { x: ys, y: ys.map(function (y) { return sim[y].ESA_B9_PCT_GDP; }), mode: "lines+markers", name: en ? "ESA Simulated" : "ESA Simulat", line: { color: "#1E5B88", width: 3 } },
      { x: ys, y: ys.map(function (y) { return sim[y].SOLD_PCT_GDP; }), mode: "lines+markers", name: en ? "Cash Simulated" : "Cash Simulat", line: { color: "#C59B27", width: 2.2, dash: "dash" } },
      { x: [2024, 2031], y: [-3.0, -3.0], mode: "lines", name: en ? "EU 3% Limit" : "Prag UE -3.0%", line: { color: "#DC2626", width: 1.5, dash: "dot" } }
    ], {
      title: { text: en ? "Budget Balances (% of GDP): Baseline vs. Simulated" : "Solduri Bugetare (% din PIB): Baseline vs. Simulat", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 42, r: 16, b: 78, l: 48 },
      yaxis: { title: "% PIB" },
      legend: { orientation: "h", y: -0.28, x: 0.5, xanchor: "center", font: { size: 10.5 } },
      height: 330,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // 2. EDP Debt & GFN
    Plotly.react(byId("fig_sim_debt_gfn"), [
      { x: ys, y: ys.map(function (y) { return base[y].EDP_DEBT_PCT_GDP; }), mode: "lines+markers", name: en ? "EDP Debt Baseline" : "Datorie EDP Baseline", line: { color: "#64748B", width: 2, dash: "dot" } },
      { x: ys, y: ys.map(function (y) { return sim[y].EDP_DEBT_PCT_GDP; }), mode: "lines+markers", name: en ? "EDP Debt Simulated" : "Datorie EDP Simulat", line: { color: "#0B1F33", width: 3 } },
      { x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return sim[y].GFN_PCT_GDP; }), type: "bar", name: en ? "GFN Sim (% GDP)" : "GFN Simulat (% PIB)", yaxis: "y2", marker: { color: "rgba(197,155,39,0.42)" } },
      { x: [2024, 2031], y: [60, 60], mode: "lines", name: en ? "Maastricht 60%" : "Prag 60% PIB", line: { color: "#DC2626", width: 1.5, dash: "dot" } }
    ], {
      title: { text: en ? "EDP Public Debt & GFN (% of GDP)" : "Datoria Publică EDP & Necesarul de Finanțare GFN (% PIB)", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 42, r: 52, b: 82, l: 48 },
      yaxis: { title: en ? "Debt % GDP" : "Datorie % PIB" },
      yaxis2: { title: "GFN % PIB", overlaying: "y", side: "right", range: [0, 26], showgrid: false, tickformat: ".1f" },
      legend: { orientation: "h", y: -0.30, x: 0.5, xanchor: "center", font: { size: 10.5 } },
      height: 330,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // 3. Component Delta Decomposition in selected year
    const cmpY = parseInt(byId("selDeltaYear").value, 10) || 2027;
    const compSpecs = [
      ["TVA", "TVA", 1],
      ["ACCIZE", "Accize", 1],
      ["IMPOZIT_PROFIT", "Profit (CIT)", 1],
      ["IMPOZIT_VENIT", "Venit (IVG)", 1],
      ["CONTRIBUTII", "CAS/CASS", 1],
      ["VEN_NEFISCALE", "Nefiscale", 1],
      ["UE_TOTAL_GRANT_REV", "Granturi UE", 1],
      ["PERSONAL", "Personal", -1],
      ["PENSII_TOTAL", "Pensii", -1],
      ["ALTE_PRESTATII_SOCIALE", "Alte Sociale", -1],
      ["BUNURI_SERVICII", "Bunuri/Serv.", -1],
      ["DOBANZI", "Dobânzi", -1],
      ["CAPITAL", "Capital Nat.", -1],
      ["UE_TOTAL_EXP", "Chelt. UE", -1]
    ];
    const cx = compSpecs.map(function (s) { return s[1]; });
    const cy = compSpecs.map(function (s) {
      const rawDiff = (sim[cmpY][s[0]] - base[cmpY][s[0]]) / 1000.0;
      return Number((rawDiff * s[2]).toFixed(2));
    });
    Plotly.react(byId("fig_sim_delta_comp"), [{
      type: "bar",
      x: cx,
      y: cy,
      marker: { color: cy.map(function (v) { return v >= 0 ? "#166534" : "#B91C1C"; }) },
      text: cy.map(function (v) { return fmtSigned(v, 1, ""); }),
      textposition: "outside"
    }], {
      title: { text: (en ? "Budget Balance Impact by Component vs. CNSP Baseline (" : "Impact asupra Soldului Bugetar pe Componente vs. CNSP (") + cmpY + (en ? ", bn RON)" : ", mld. RON)"), font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 42, r: 16, b: 92, l: 50 },
      yaxis: { title: en ? "bn RON (+ improves balance)" : "mld. RON (+ reduce deficitul)", zeroline: true, zerolinecolor: "#94A3B8" },
      xaxis: { tickangle: -25, tickfont: { size: 10 } },
      height: 330,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    // 4. Key Spending Mix (Simulated 2026-2031, bn RON)
    Plotly.react(byId("fig_sim_structure"), [
      { type: "bar", x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return sim[y].PENSII_TOTAL / 1000.0; }), name: en ? "Pensions" : "Pensii", marker: { color: "#0F2942" } },
      { type: "bar", x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return sim[y].ALTE_PRESTATII_SOCIALE / 1000.0; }), name: en ? "Other Social" : "Alte Prestații", marker: { color: "#38BDF8" } },
      { type: "bar", x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return sim[y].PERSONAL / 1000.0; }), name: en ? "Public Wages" : "Personal", marker: { color: "#1E5B88" } },
      { type: "bar", x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return sim[y].BUNURI_SERVICII / 1000.0; }), name: en ? "Goods & Serv." : "Bunuri & Serv.", marker: { color: "#64748B" } },
      { type: "bar", x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return sim[y].DOBANZI / 1000.0; }), name: en ? "Interest" : "Dobânzi", marker: { color: "#C62828" } },
      { type: "bar", x: YEARS_FCT, y: YEARS_FCT.map(function (y) { return (sim[y].CAPITAL + sim[y].UE_TOTAL_EXP) / 1000.0; }), name: en ? "Capex + EU Funds" : "Capital + Fonduri UE", marker: { color: "#2E7D32" } }
    ], {
      barmode: "stack",
      title: { text: en ? "Simulated Core Expenditure Structure (bn RON)" : "Structura Cheltuielilor Principale Simulate (mld. RON)", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 42, r: 16, b: 84, l: 52 },
      yaxis: { title: en ? "bn RON" : "mld. RON" },
      legend: { orientation: "h", y: -0.29, x: 0.5, xanchor: "center", font: { size: 10.2 } },
      height: 330,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });
  }

  function getFullTableSchema() {
    const en = currentLang === "en";
    return [
      { type: "sec", cat: "all", label: en ? "0. MACROECONOMIC FRAMEWORK" : "0. CADRUL MACROECONOMIC" },
      { cat: "all", key: "nominal_gdp_mron", kind: "money", cls: "subtotal-row", label: en ? "Nominal GDP" : "PIB Nominal" },
      { cat: "all", key: "real_gdp_growth_pct", kind: "pct", label: en ? "Real GDP Growth (%)" : "Creștere PIB Real (%)" },
      { cat: "all", key: "cpi_avg_pct", kind: "pct", label: en ? "CPI Inflation Avg / A12 (%)" : "Inflație Medie IPC / A12 (%)" },
      { cat: "all", key: "eur_ron_avg", kind: "fx", label: en ? "EUR/RON Avg Rate" : "Curs Mediu EUR/RON" },
      { cat: "all", key: "output_gap_pct", kind: "pct", label: en ? "Output Gap (% potential GDP)" : "Output Gap (% PIB potențial)" },

      { type: "sec", cat: "rev", label: en ? "I. CONSOLIDATED GENERAL BUDGET REVENUES (CASH)" : "I. VENITURI TOTALE BUGET GENERAL CONSOLIDAT (CASH)" },
      { cat: "rev", key: "VENITURI", kind: "money", cls: "total-row", label: en ? "TOTAL REVENUES (VENITURI)" : "TOTAL VENITURI BGC" },
      { cat: "rev", key: "VEN_FISCALE", kind: "money", cls: "subtotal-row", label: en ? "I.1 Tax Revenues (subtotal)" : "I.1 Venituri Fiscale (subtotal)" },
      { cat: "rev", key: "TVA", kind: "money", cls: "sub-row", label: en ? "Value Added Tax (VAT)" : "Taxa pe Valoarea Adăugată (TVA)" },
      { cat: "rev", key: "ACCIZE", kind: "money", cls: "sub-row", label: en ? "Excise Duties" : "Accize (carburanți, tutun, alcool)" },
      { cat: "rev", key: "IMPOZIT_PROFIT", kind: "money", cls: "sub-row", label: en ? "Corporate Income Tax (CIT / IMCA)" : "Impozit pe profit (incl. IMCA)" },
      { cat: "rev", key: "IMPOZIT_VENIT", kind: "money", cls: "sub-row", label: en ? "Personal Income & Dividend Tax (PIT)" : "Impozit pe venit, salarii & dividende" },
      { cat: "rev", key: "PROPRIETATE", kind: "money", cls: "sub-row", label: en ? "Property Taxes" : "Impozite și taxe pe proprietate" },
      { cat: "rev", key: "ALTE_FISCALE", kind: "money", cls: "sub-row", label: en ? "Other Tax Revenues" : "Alte impozite și taxe fiscale" },
      { cat: "rev", key: "CONTRIBUTII", kind: "money", label: en ? "I.2 Social Contributions (CAS/CASS/CAM)" : "I.2 Contribuții de asigurări sociale (CAS/CASS/CAM)" },
      { cat: "rev", key: "VEN_NEFISCALE", kind: "money", label: en ? "I.3 Non-Tax Revenues (SOE dividends, fees)" : "I.3 Venituri nefiscale (dividende stat, taxe, redevențe)" },
      { cat: "rev", key: "UE_COHESION_GRANT_REV", kind: "money", label: en ? "I.4 EU Cohesion & Agri Grants (FEN)" : "I.4 Sume primite de la UE — Coeziune & Agricultură (FEN)" },
      { cat: "rev", key: "UE_PNRR_GRANT_REV", kind: "money", label: en ? "I.5 EU RRF / PNRR Grants" : "I.5 Sume aferente PNRR — componenta Granturi" },
      { cat: "rev", key: "NON_EU_CAP_DON_REV", kind: "money", label: en ? "I.6 Capital Revenues & Donations" : "I.6 Venituri din capital, donații & alte transferuri" },

      { type: "sec", cat: "exp", label: en ? "II. CONSOLIDATED GENERAL BUDGET EXPENDITURES (CASH)" : "II. CHELTUIELI TOTALE BUGET GENERAL CONSOLIDAT (CASH)" },
      { cat: "exp", key: "CHELTUIELI", kind: "money", cls: "total-row", label: en ? "TOTAL EXPENDITURES (CHELTUIELI)" : "TOTAL CHELTUIELI BGC" },
      { cat: "exp", key: "PERSONAL", kind: "money", label: en ? "II.1 Public Sector Wages (PERSONAL)" : "II.1 Cheltuieli de personal" },
      { cat: "exp", key: "BUNURI_SERVICII", kind: "money", label: en ? "II.2 Goods and Services" : "II.2 Bunuri și servicii" },
      { cat: "exp", key: "DOBANZI", kind: "money", label: en ? "II.3 Debt Interest (Cash, Endogenous)" : "II.3 Dobânzi aferente datoriei publice (Cash, endogene)" },
      { cat: "exp", key: "SUBVENTII", kind: "money", label: en ? "II.4 Subsidies" : "II.4 Subvenții" },
      { cat: "exp", key: "ASISTENTA_SOCIALA", kind: "money", cls: "subtotal-row", label: en ? "II.5 Social Assistance (total)" : "II.5 Asistență socială (total)" },
      { cat: "exp", key: "PENSII_TOTAL", kind: "money", cls: "sub-row", label: en ? "↳ Public & Special Pensions (68% base)" : "↳ din care: Pensii publice și speciale (68% bază)" },
      { cat: "exp", key: "ALTE_PRESTATII_SOCIALE", kind: "money", cls: "sub-row", label: en ? "↳ Other Social Benefits (allowances, aid)" : "↳ din care: Alte prestații (alocații, indemnizații, ajutoare)" },
      { cat: "exp", key: "CAPITAL", kind: "money", label: en ? "II.6 National Capital Expenditure (Capex)" : "II.6 Cheltuieli de capital (buget național)" },
      { cat: "exp", key: "UE_FEN_EXP", kind: "money", label: en ? "II.7 EU Cohesion Projects (FEN)" : "II.7 Proiecte fonduri externe nerambursabile (FEN)" },
      { cat: "exp", key: "UE_PNRR_GRANT_EXP", kind: "money", label: en ? "II.8 EU PNRR Grant Projects" : "II.8 Proiecte PNRR — componenta Grant" },
      { cat: "exp", key: "UE_PNRR_LOAN_EXP", kind: "money", label: en ? "II.9 EU PNRR Loan Projects (0 rev)" : "II.9 Proiecte PNRR — componenta Împrumut (0 venit)" },
      { cat: "exp", key: "SAFE_LOAN_EXP", kind: "money", label: en ? "II.10 EU SAFE Defense Loans (0 rev)" : "II.10 Cheltuieli apărare SAFE — Împrumut UE (0 venit)" },
      { cat: "exp", key: "ALTE_TRANSFERURI", kind: "money", label: en ? "II.11 Other Transfers" : "II.11 Alte transferuri interne și externe" },
      { cat: "exp", key: "ALTE_CHELTUIELI_NET", kind: "money", label: en ? "II.12 Other Net Expenditures & Reserves" : "II.12 Alte cheltuieli nete și fonduri de rezervă" },

      { type: "sec", cat: "esa", label: en ? "III. BALANCES, CASH–ESA 2010 BRIDGE & PBSNTM RULE" : "III. SOLDURI BUGETARE, PUNTEA CASH–ESA 2010 & REGULA PBSNTM" },
      { cat: "esa", key: "SOLD", kind: "money", cls: "balance-row", label: en ? "Cash Budget Balance (SOLD)" : "Sold Bugetar Cash (VENITURI − CHELTUIELI)" },
      { cat: "esa", key: "SOLD_PRIMAR", kind: "money", label: en ? "Cash Primary Balance" : "Sold Primar Cash" },
      { cat: "esa", key: "ACCRUED_INT_ADJ_MRON", kind: "money", cls: "sub-row", label: en ? "Accrued Interest Adj. (D.41 vs Cash)" : "Ajustare dobânzi accrual (D.41 vs. Cash)" },
      { cat: "esa", key: "EU_SAFE_TIMING_ADJ_MRON", kind: "money", cls: "sub-row", label: en ? "EU / SAFE Delivery Timing Adj." : "Ajustare timing livrări SAFE / UE" },
      { cat: "esa", key: "PAYABLES_OTHER_ADJ_MRON", kind: "money", cls: "sub-row", label: en ? "Payables & S.13 Coverage Adj." : "Ajustare arierate și perimetru S.13" },
      { cat: "esa", key: "ESA_B9_MRON", kind: "money", cls: "balance-row", label: en ? "ESA 2010 Net Lending / Borrowing (B.9)" : "Sold ESA 2010 General Government (B.9)" },
      { cat: "esa", key: "ESA_D41_MRON", kind: "money", label: en ? "ESA 2010 Accrued Interest (D.41)" : "Dobânzi ESA 2010 accrual (D.41)" },
      { cat: "esa", key: "CAB_PCT_GDP", kind: "pct", label: en ? "Cyclically Adjusted Balance (CAB, % GDP)" : "Sold Structural Ajustat Ciclic (CAB, % PIB)" },
      { cat: "esa", key: "SPB_PCT_GDP", kind: "pct", label: en ? "Structural Primary Balance (SPB, % GDP)" : "Sold Primar Structural (SPB, % PIB)" },
      { cat: "esa", key: "NET_PRIMARY_BEFORE_DRM_MRON", kind: "money", label: en ? "Net Primary Exp. before DRM (PBSNTM)" : "Cheltuieli primare nete înainte de DRM (PBSNTM)" },
      { cat: "esa", key: "DRM_INCREMENTAL_MRON", kind: "money", label: en ? "Incremental DRM Tax Measures" : "Măsuri discreționare venituri (DRM incremental)" },
      { cat: "esa", key: "NET_EXP_GROWTH_PCT", kind: "pct", label: en ? "Net Expenditure Growth (%)" : "Ritm creștere cheltuieli primare nete (%)" },
      { cat: "esa", key: "CEILING_EDP_PCT", kind: "pct", label: en ? "Revised EDP Ceiling (%)" : "Plafon EDP revizuit (%)" },
      { cat: "esa", key: "CUMUL_DEV_EDP_PCT_GDP", kind: "pct", label: en ? "Control Account Cum. Dev. (% GDP)" : "Deviație cumulată Cont de Control (% PIB)" },

      { type: "sec", cat: "fin", label: en ? "IV. 5-CHANNEL GFN FINANCING, SPREADS & EDP DEBT" : "IV. FINANȚAREA GFN (5 CANALE), SPREAD-URI & DATORIA PUBLICĂ EDP" },
      { cat: "fin", key: "REDEMPTIONS_TOTAL_MRON", kind: "money", label: en ? "Total Debt Redemptions (existing + new)" : "Amortizări capital (stoc existent + cohorte noi)" },
      { cat: "fin", key: "BUFFER_CHANGE_MRON", kind: "money", label: en ? "Treasury Buffer Change" : "Variație buffer Trezorerie" },
      { cat: "fin", key: "GFN_MRON", kind: "money", cls: "total-row", label: en ? "Gross Financing Needs (GFN)" : "Necesar Brut de Finanțare (GFN)" },
      { cat: "fin", key: "ISS_CONCESSIONAL_EU_MRON", kind: "money", cls: "sub-row", label: en ? "↳ 1. Concessional EU Loans (PNRR/SAFE)" : "↳ 1. Împrumuturi concesionale UE (PNRR/SAFE)" },
      { cat: "fin", key: "ISS_RETAIL_MRON", kind: "money", cls: "sub-row", label: en ? "↳ 2. Retail (Tezaur & Fidelis)" : "↳ 2. Titluri Retail (Tezaur & Fidelis)" },
      { cat: "fin", key: "ISS_DOM_RON_TBILLS_MRON", kind: "money", cls: "sub-row", label: en ? "↳ 3. Domestic RON T-Bills (<1Y)" : "↳ 3. Certificate Trezorerie RON (<1 an)" },
      { cat: "fin", key: "ISS_DOM_RON_BONDS_MRON", kind: "money", cls: "sub-row", label: en ? "↳ 4. Domestic RON Benchmark Bonds" : "↳ 4. Obligațiuni interne benchmark RON" },
      { cat: "fin", key: "ISS_EUROBONDS_TOTAL_MRON", kind: "money", cls: "sub-row", label: en ? "↳ 5. External Eurobonds (EUR + USD)" : "↳ 5. Eurobonduri piețe externe (EUR + USD)" },
      { cat: "fin", key: "ASW_10Y_EUR_BPS", kind: "bps", label: en ? "Endogenous ASW 10Y EUR Spread (bps)" : "Spread endogen ASW 10Y EUR (bps)" },
      { cat: "fin", key: "RO_YIELD_RON_10Y_PCT", kind: "pct", label: en ? "Sovereign Yield RON 10Y (%)" : "Randament suveran RON 10Y (%)" },
      { cat: "fin", key: "BANKS_EX_P2_PCT_ASSETS", kind: "pct", label: en ? "Commercial Banks ex-Pillar II (% assets)" : "Expunere bănci ex-Pilon II (% active bancare)" },
      { cat: "fin", key: "EDP_DEBT_MRON", kind: "money", cls: "balance-row", label: en ? "EDP Gross Public Debt (total)" : "Stoc Datorie Publică Brută EDP (total)" },
      { cat: "fin", key: "DEBT_RON_MRON", kind: "money", cls: "sub-row", label: en ? "↳ Debt in RON" : "↳ Datorie denominată în RON" },
      { cat: "fin", key: "DEBT_EUR_MRON", kind: "money", cls: "sub-row", label: en ? "↳ Debt in EUR" : "↳ Datorie denominată în EUR" },
      { cat: "fin", key: "DEBT_USD_MRON", kind: "money", cls: "sub-row", label: en ? "↳ Debt in USD" : "↳ Datorie denominată în USD" },
      { cat: "fin", key: "DELTA_DEBT_PCT_GDP", kind: "pct", cls: "subtotal-row", label: en ? "Snowball: Δ Debt (pp GDP)" : "Snowball: Δ Datorie (pp PIB)" },
      { cat: "fin", key: "PB_CONTRIB_PP", kind: "pct", cls: "sub-row", label: en ? "↳ Primary Balance Contrib. (pp)" : "↳ Contribuție Sold Primar (pp)" },
      { cat: "fin", key: "SNOWBALL_R_MINUS_G_PP", kind: "pct", cls: "sub-row", label: en ? "↳ (r − g) Interest-Growth Effect (pp)" : "↳ Efect (r − g) dobândă–creștere (pp)" },
      { cat: "fin", key: "FX_REVAL_CONTRIB_PP", kind: "pct", cls: "sub-row", label: en ? "↳ FX Revaluation (pp)" : "↳ Reevaluare valutară FX (pp)" },
      { cat: "fin", key: "SFA_CONTRIB_PP", kind: "pct", cls: "sub-row", label: en ? "↳ Stock-Flow Adjustment SFA (pp)" : "↳ Ajustare stoc-flux SFA (pp)" }
    ];
  }

  function formatTableCell(row, base, sim, y, unit) {
    const k = row.key;
    const sv = sim[y][k];
    const bv = base[y][k];
    const gdpS = sim[y].nominal_gdp_mron;
    const gdpB = base[y].nominal_gdp_mron;
    if (sv === null || sv === undefined || !Number.isFinite(sv)) return { txt: "—", cls: "" };

    if (row.kind === "pct") {
      if (unit === "d_bln" || unit === "d_pp") {
        const d = sv - bv;
        return { txt: fmtSigned(d, 2, " pp"), cls: Math.abs(d) < 0.005 ? "" : "" };
      }
      return { txt: fmtNum(sv, 2) + "%", cls: "" };
    }
    if (row.kind === "fx") {
      return { txt: unit === "d_bln" || unit === "d_pp" ? fmtSigned(sv - bv, 3, "") : fmtNum(sv, 2), cls: "" };
    }
    if (row.kind === "bps") {
      return { txt: unit === "d_bln" || unit === "d_pp" ? fmtSigned(sv - bv, 1, " bps") : fmtNum(sv, 1), cls: "" };
    }

    // money rows
    if (unit === "bln") return { txt: fmtNum(sv / 1000.0, 2), cls: "" };
    if (unit === "mln") return { txt: fmtNum(sv, 0), cls: "" };
    if (unit === "pct_gdp") return { txt: fmtNum(sv / gdpS * 100.0, 2) + "%", cls: "" };
    if (unit === "yoy") {
      if (y === 2024 || !sim[y - 1] || !Number.isFinite(sim[y - 1][k]) || Math.abs(sim[y - 1][k]) < 1.0) {
        return { txt: "—", cls: "" };
      }
      const g = (sv / sim[y - 1][k] - 1.0) * 100.0;
      return { txt: fmtSigned(g, 2, "%"), cls: "" };
    }
    if (unit === "d_bln") {
      const d = (sv - bv) / 1000.0;
      return { txt: Math.abs(d) < 0.005 ? "0.00" : fmtSigned(d, 2, ""), cls: Math.abs(d) < 0.005 ? "" : (d > 0 ? "pos-delta" : "neg-delta") };
    }
    if (unit === "d_pp") {
      const d = (sv / gdpS * 100.0) - (bv / gdpB * 100.0);
      return { txt: Math.abs(d) < 0.005 ? "0.00" : fmtSigned(d, 2, " pp"), cls: Math.abs(d) < 0.005 ? "" : (d > 0 ? "pos-delta" : "neg-delta") };
    }
    return { txt: fmtNum(sv / 1000.0, 2), cls: "" };
  }

  function renderFullBudgetTable(base, sim) {
    const unitRaw = byId("selTableUnit").value;
    const unit = ALLOWED_UNITS.indexOf(unitRaw) >= 0 ? unitRaw : "bln";
    const catRaw = byId("selTableCat").value;
    const cat = ALLOWED_CATS.indexOf(catRaw) >= 0 ? catRaw : "all";

    const tbody = byId("fullBudgetBody");
    tbody.replaceChildren();
    const schema = getFullTableSchema();

    for (let i = 0; i < schema.length; i++) {
      const row = schema[i];
      if (cat !== "all" && row.cat !== cat && !(cat === "all")) continue;

      const tr = document.createElement("tr");
      if (row.type === "sec") {
        tr.className = "sec-row";
        const td = document.createElement("td");
        td.colSpan = 9;
        td.textContent = row.label;
        tr.appendChild(td);
        tbody.appendChild(tr);
        continue;
      }

      if (row.cls) tr.className = row.cls;
      const tdLbl = document.createElement("td");
      tdLbl.textContent = row.label;
      tr.appendChild(tdLbl);

      for (let yi = 0; yi < YEARS_ALL.length; yi++) {
        const y = YEARS_ALL[yi];
        const cell = formatTableCell(row, base, sim, y, unit);
        const td = document.createElement("td");
        td.textContent = cell.txt;
        if (cell.cls) td.className = cell.cls;
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  function renderMonthlySection(monthlyRows) {
    if (typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const labels = monthlyRows.map(function (r) { return r.Luna; });
    Plotly.react(byId("fig_monthly_path"), [
      { type: "bar", x: labels, y: monthlyRows.map(function (r) { return r.VENITURI / 1000.0; }), name: en ? "Revenues (bn)" : "Venituri (mld.)", marker: { color: "rgba(30,91,136,0.75)" } },
      { type: "bar", x: labels, y: monthlyRows.map(function (r) { return r.CHELTUIELI / 1000.0; }), name: en ? "Expenditures (bn)" : "Cheltuieli (mld.)", marker: { color: "rgba(198,40,40,0.72)" } },
      { type: "scatter", mode: "lines+markers", x: labels, y: monthlyRows.map(function (r) { return r.SOLD / 1000.0; }), name: en ? "Monthly Balance (bn)" : "Sold Lunar (mld.)", line: { color: "#0B1F33", width: 2.5 } }
    ], {
      barmode: "group",
      title: { text: en ? "Monthly BGC Execution & Forecast (2026-01 .. 2027-12, bn RON)" : "Profilul Lunar al Execuției și Proiecției BGC (2026-01 .. 2027-12, mld. RON)", font: { size: 13.5, color: "#0B1F33" } },
      margin: { t: 42, r: 18, b: 86, l: 50 },
      yaxis: { title: en ? "bn RON" : "mld. RON", zeroline: true, zerolinecolor: "#94A3B8" },
      xaxis: { tickangle: -35, tickfont: { size: 9.5 } },
      legend: { orientation: "h", y: -0.32, x: 0.5, xanchor: "center", font: { size: 10.5 } },
      height: 340,
      plot_bgcolor: "#FFFFFF",
      paper_bgcolor: "#FFFFFF"
    }, { responsive: true, displaylogo: false });

    const tbody = byId("monthlyTableBody");
    tbody.replaceChildren();
    const cols = ["VENITURI", "TVA", "ACCIZE", "CONTRIBUTII", "IMPOZIT_VENIT", "IMPOZIT_PROFIT", "CHELTUIELI", "PERSONAL", "BUNURI_SERVICII", "DOBANZI", "ASISTENTA_SOCIALA", "CAPITAL", "SOLD"];
    for (let i = 0; i < monthlyRows.length; i++) {
      const r = monthlyRows[i];
      const tr = document.createElement("tr");
      const tdM = document.createElement("td");
      tdM.textContent = r.Luna + " ";
      const sp = document.createElement("span");
      sp.className = r.is_observed ? "monthly-badge-obs" : "monthly-badge-fct";
      sp.textContent = r.is_observed ? (en ? "ACT" : "REAL") : (en ? "FCT" : "PRG");
      tdM.appendChild(sp);
      tr.appendChild(tdM);
      for (let c = 0; c < cols.length; c++) {
        const td = document.createElement("td");
        td.textContent = fmtNum(r[cols[c]] / 1000.0, 2);
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  function updateSolverStatusBar(simRes, c) {
    const bar = byId("solverStatusBar");
    if (!bar) return;
    const en = currentLang === "en";
    const ok = simRes.converged && parityReport.ok;
    bar.classList.toggle("warn", !ok);
    const revDiff = Math.abs(simRes.panel[2031].VENITURI - (
      simRes.panel[2031].TVA + simRes.panel[2031].ACCIZE + simRes.panel[2031].IMPOZIT_PROFIT +
      simRes.panel[2031].IMPOZIT_VENIT + simRes.panel[2031].PROPRIETATE + simRes.panel[2031].ALTE_FISCALE +
      simRes.panel[2031].CONTRIBUTII + simRes.panel[2031].VEN_NEFISCALE + simRes.panel[2031].UE_COHESION_GRANT_REV +
      simRes.panel[2031].UE_PNRR_GRANT_REV + simRes.panel[2031].NON_EU_CAP_DON_REV
    ));
    const snowDiff = Math.abs(simRes.panel[2031].DEBT_DECOMP_DIFF || 0.0);
    const regName = MACRO_REGIMES_DATA.regimes[c.macroRegime][en ? "short_en" : "short_ro"];
    bar.textContent = (en ? "Fixed-Point Solver: " : "Solver Punct Fix: ") +
      (simRes.converged ? "CONVERGED" : "MAX_ITER") + " (" + simRes.iterations + " it.) | " +
      (en ? "Macro: " : "Regim Macro: ") + regName + " | " +
      (en ? "Accounting Residual: " : "Reziduu Contabil: ") + revDiff.toFixed(2) + " RON | " +
      "Snowball: " + snowDiff.toExponential(1) + " pp | " +
      (en ? "Python Parity Max Err: " : "Paritate Python Max Err: ") + parityReport.maxErrMron.toFixed(4) + " mRON";
  }

  function recomputeAll() {
    const c = readControls();
    updateControlBadges(c);
    document.querySelectorAll(".regime-card").forEach(function (el) {
      el.classList.toggle("active", el.getAttribute("data-regime") === c.macroRegime);
    });

    if (!lastBaselinePanel) {
      lastBaselinePanel = runIntegratedSolver({ macro_regime: "cnsp_baseline" }, true, null).panel;
    }
    const ov = buildOverridesFromControls(c);
    const simRes = runIntegratedSolver(ov, c.enableFeedback, null);
    lastSimPanel = simRes.panel;
    lastMonthlyPanel = buildMonthlyPath2026_2027(lastSimPanel);

    updateSolverStatusBar(simRes, c);
    updateKpiCards(lastBaselinePanel, lastSimPanel);
    renderMacroCharts(c.macroRegime);
    renderSimCharts(lastBaselinePanel, lastSimPanel);
    renderFullBudgetTable(lastBaselinePanel, lastSimPanel);
    renderMonthlySection(lastMonthlyPanel);
  }

  function resetLeverInputs(vals) {
    const defaults = {
      selMacroRegime: "cnsp_baseline",
      selStartYear: "2027",
      chkMacroFeedback: true,
      slVatStd: 0,
      slVatRed: 0,
      slVatGap: 0,
      slExcise: 0,
      slMinWage: 0,
      slPit: 0,
      slCasCass: 0,
      slCit: 0,
      chkKeepImca: false,
      slDivTax: 0,
      slPropNontax: 0,
      selPensionMode: "capped_pbsntm",
      slVprDelta: 0,
      slOtherSocial: 0,
      slPubWage: 0,
      slPubEmp: 0,
      slBsSub: 0,
      slCapex: 0,
      slEuAbsorb: 0
    };
    const merged = Object.assign({}, defaults, vals || {});
    const keys = Object.keys(merged);
    for (let i = 0; i < keys.length; i++) {
      const k = keys[i];
      const el = byId(k);
      if (!el) continue;
      if (el.type === "checkbox") el.checked = Boolean(merged[k]);
      else el.value = String(merged[k]);
    }
    recomputeAll();
  }

  function exportCsv() {
    if (!lastSimPanel || !lastBaselinePanel) return;
    const schema = getFullTableSchema().filter(function (r) { return r.type !== "sec"; });
    const lines = [["Indicator", "Unit"].concat(YEARS_ALL.map(String)).join(",")];
    for (let i = 0; i < schema.length; i++) {
      const r = schema[i];
      const unitLbl = r.kind === "money" ? "mil_RON" : (r.kind === "pct" ? "pct" : (r.kind === "bps" ? "bps" : "EUR_RON"));
      const safeLbl = '"' + r.label.replace(/"/g, '""') + '"';
      const vals = YEARS_ALL.map(function (y) {
        const v = lastSimPanel[y][r.key];
        return (v === null || v === undefined || !Number.isFinite(v)) ? "" : Number(v).toFixed(3);
      });
      lines.push([safeLbl, unitLbl].concat(vals).join(","));
    }
    const blob = new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.setAttribute("href", url);
    a.setAttribute("download", "RO_BGC_Forecast_Simulat_2024_2031.csv");
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function setLanguage(lang) {
    currentLang = lang === "en" ? "en" : "ro";
    document.body.classList.toggle("lang-ro", currentLang === "ro");
    document.body.classList.toggle("lang-en", currentLang === "en");
    document.documentElement.lang = currentLang;
    byId("btnLangRo").classList.toggle("active", currentLang === "ro");
    byId("btnLangEn").classList.toggle("active", currentLang === "en");
    recomputeAll();
  }

  function init() {
    if (typeof BUDGET_MODEL_PARAMS === "undefined" || typeof MACRO_REGIMES_DATA === "undefined") return;
    runParitySelfCheck();

    byId("btnLangRo").addEventListener("click", function () { setLanguage("ro"); });
    byId("btnLangEn").addEventListener("click", function () { setLanguage("en"); });

    document.querySelectorAll(".regime-card").forEach(function (btn) {
      btn.addEventListener("click", function () {
        byId("selMacroRegime").value = btn.getAttribute("data-regime");
        recomputeAll();
      });
    });

    const inputIds = [
      "selMacroRegime", "selStartYear", "chkMacroFeedback",
      "slVatStd", "slVatRed", "slVatGap", "slExcise",
      "slMinWage", "slPit", "slCasCass", "slCit", "chkKeepImca", "slDivTax", "slPropNontax",
      "selPensionMode", "slVprDelta", "slOtherSocial", "slPubWage", "slPubEmp",
      "slBsSub", "slCapex", "slEuAbsorb", "selDeltaYear"
    ];
    for (let i = 0; i < inputIds.length; i++) {
      const el = byId(inputIds[i]);
      if (!el) continue;
      el.addEventListener("input", recomputeAll);
      el.addEventListener("change", recomputeAll);
    }

    byId("selTableUnit").addEventListener("change", function () {
      if (lastBaselinePanel && lastSimPanel) renderFullBudgetTable(lastBaselinePanel, lastSimPanel);
    });
    byId("selTableCat").addEventListener("change", function () {
      if (lastBaselinePanel && lastSimPanel) renderFullBudgetTable(lastBaselinePanel, lastSimPanel);
    });
    byId("btnExportCsv").addEventListener("click", exportCsv);

    byId("presetBase").addEventListener("click", function () { resetLeverInputs({}); });
    byId("presetInternal").addEventListener("click", function () { resetLeverInputs({ selMacroRegime: "internal_models_baseline" }); });
    byId("presetSocial").addEventListener("click", function () {
      resetLeverInputs({ selMacroRegime: "cnsp_baseline", selStartYear: "2027", slMinWage: 12, selPensionMode: "statutory_l360", slOtherSocial: 5 });
    });
    byId("presetMixS1").addEventListener("click", function () {
      resetLeverInputs({
        selMacroRegime: "cnsp_baseline", selStartYear: "2027",
        slVatStd: 1, slVatGap: 0.7, chkKeepImca: true, slPubEmp: -0.3, slPubWage: -0.9, slBsSub: -2
      });
    });
    byId("presetTaxReform").addEventListener("click", function () {
      resetLeverInputs({
        selMacroRegime: "cnsp_baseline", selStartYear: "2027",
        slVatStd: 2, slVatGap: 0.7, slPit: 2, slCit: 0.5, chkKeepImca: true, slDivTax: 2, slExcise: 5, slPropNontax: 10
      });
    });
    byId("presetExpCut").addEventListener("click", function () {
      resetLeverInputs({
        selMacroRegime: "cnsp_baseline", selStartYear: "2027",
        slPubEmp: -0.75, slPubWage: -1.25, slVprDelta: -1.0, slBsSub: -5
      });
    });
    byId("presetEuBoost").addEventListener("click", function () {
      resetLeverInputs({
        selMacroRegime: "internal_models_baseline", selStartYear: "2027",
        slEuAbsorb: 15, slCapex: 10
      });
    });

    recomputeAll();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
