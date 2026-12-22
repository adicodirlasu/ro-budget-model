# Raport Faza 4 — Finanțarea Deficitului, Datoria Publică (DSA), Puntea Cash–ESA, Regula PBSNTM și Bucla de Feedback Macro-Fiscal

**Proiect:** Model de Forecast, Finanțare și Analiză a Scenariilor pentru Bugetul General Consolidat (BGC) al României  
**Faza:** 4 (Modulele 5, 6, 7 și Solver-ul Cuplat în Punct Fix `integrated_solver.py`)  
**Stadiu:** Finalizat și validat integral (`5/5` suite de teste trecute: Fazele 1, 1b, 2, 3 și 4)

---

## 1. Rezumat Executiv

Faza 4 închide bucla completă **BGC Cash ↔ Punte Cash–ESA & Regulă PBSNTM ↔ Finanțare & Dobânzi Endogene ↔ Datorie Publică EDP (DSA) ↔ Feedback Macro-Fiscal** printr-un algoritm de punct fix (`run_integrated_model`, convergență în 21 de iterații cu `max_diff = 4.41e-4` mil. RON):

1. **Efectul cuplării dobânzii endogene („doom-loop” moderat pe serviciul datoriei):** Față de traiectoria exogenă provizorie din Faza 3 (`93.0 mld. RON` dobânzi în 2031), modelarea cohortelor noi de finanțare la randamente de piață (`RO_YIELD_RON_10Y` între `7.45%` în 2026 și `5.95%` în 2031, `RO_YIELD_EUR_10Y` între `6.41%` și `5.50%`) urcă dobânzile cash endogene la **`110.13 mld. RON` (`3.94% PIB`) în 2031** (`+17.1 mld. RON` față de Faza 3). În 2026, dobânda endogenă (`65.65 mld. RON`) se aliniază la **`-0.28%`** față de nowcast-ul sezonier pe 10 luni (`65.84 mld. RON`).
2. **Dinamica Datoriei EDP și efectul „bulgărelui de zăpadă” (`r - g`):** Datoria publică brută (ESA/EDP) urcă de la **`58.94% PIB`** (`1,137.59 mld. RON`) în 2025 la **`60.81% PIB`** în 2026 (depășind pragul de avertizare de `60%`) și continuă spre **`68.60% PIB`** (`1,915.64 mld. RON`) în 2031. Deși soldul primar cash devine practic echilibrat până în 2030–2031, diferențialul `r - g` devine pozitiv din 2029 (`+0.20 pp` → `+0.73 pp` → **`+1.30 pp`** în 2031), contribuind cu `+0.83 pp PIB` pe an la creșterea datoriei în 2031.
3. **Necesarul Brut de Finanțare (GFN) și canalul bancar–Pilon II:** GFN rămâne ridicat, între **`249.1 mld. RON` (`11.19% PIB`) în 2027** și **`322.1 mld. RON` (`11.54% PIB`) în 2031**, impunând emisiuni brute de Eurobonduri între `12.45` și `17.16 mld. EUR/an` (după epuizarea împrumuturilor concesionale PNRR/SAFE după 2029). Cererea instituțională a **Pilonului II** (`14.8 → 19.4 mld. RON/an`) absoarbe o parte semnificativă din emisiunea netă internă, menținând expunerea suverană a băncilor comerciale (`BANKS_EX_P2_PCT_ASSETS`) în scădere graduală de la `27.70%` (2026) la `24.24%` (2031) sub scenariul baseline.
4. **Paradoxul Regulii Cheltuielilor Nete vs. Ținta ESA de `2.8% PIB`:** România respectă plafoanele de creștere a cheltuielilor primare nete **PBSNTM / EDP** pe orizontul 2026–2031 (`+2.91%..+4.12%` față de plafon `3.8%..4.6%`, cu deviație cumulată negativă `-2.80% PIB`), însă **deficitul ESA total (B.9) rămâne la `-4.22% PIB` în 2031** (`-1.42 pp PIB` peste ținta PBSNTM de `2.8% PIB`), deoarece cheltuielile cu dobânzile (`ESA D.41 = 4.08% PIB` în 2031) sunt excluse din formula cheltuielilor nete și nu sunt compensate de consolidare primară suplimentară.
5. **Validarea Feedback-ului Macro-Fiscal (Cazul tăierii UE `-20%`):** Fără feedback macro, tăierea absorbției UE pare să reducă datoria în 2031 (`67.66%` vs `68.60%` baseline). Cu **feedback macro activat** (multiplicatori FBCF/UE `0.85/0.25`), contracția PIB real (`-1.40%` în 2026 față de `-0.40%` baseline) erodează baza fiscală, astfel încât **datoria din 2031 urcă la `69.67% PIB`** (`+1.07 pp` peste baseline) și **deficitul ESA 2031 se adâncește la `-4.36% PIB`**.

---

## 2. Arhitectura Implementată în Faza 4

- [financing_and_debt.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/financing_and_debt.yaml): Ancorele EDP 2025 (`1,137.59 mld. RON`, structură valutară `48% RON / 42% EUR / 10% USD`), snapshot-ul exact MFP de serviciu al datoriei existente (`august 2026`, `debt_service_latest_snapshot.csv`), cele 5 canale de finanțare, capacitatea Retail (`~38–42 mld. RON`), parametrii Nexus bancar–Pilon II (`2026-Q3`), benchmark-urile externe și multiplicatorii macro-fiscali.
- [esa_bridge_and_rules.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/esa_bridge_and_rules.py) — **Modulul 7:** Puntea Cash–ESA (`ACCRUED_INT_ADJ`, `EU_SAFE_TIMING_ADJ`, `PAYABLES_OTHER_ADJ`), calculul `ESA_B9`, `ESA_D41`, `CAB` (cu semi-elasticitatea Mourre `0.36`), `SPB` și urmărirea conformității cu `PBSNTM_aprobat_2025-01` și `EDP_revizuit_2025-07` inclusiv alertele pe Contul de Control (`0.3%` anual / `0.6%` cumulat).
- [financing.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/financing.py) — **Modulul 5:** Urmărirea pe cohorte a rambursărilor (`1Y T-Bills`, `3Y Retail`, `5Y RON Bonds`, `9Y Eurobonds`, `15Y Concessional`), calculul exact `GFN = -SOLD + REDEMPTIONS_TOTAL + BUFFER_CHANGE`, ecuațiile calibrate ale spread-urilor (`ASW 10Y EUR`, `CDS 5Y`) și randamentelor, alocarea pe cele 5 instrumente (`eroare sumă = 0.0`), nexus-ul bancar + Pilon II și dobânda cash endogenă (`DOBANZI_ENDOGENOUS_MRON`).
- [debt_dsa.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/debt_dsa.py) — **Modulul 6:** Dinamica sub-stocurilor valutare (`RON`, `EUR`, `USD`), reevaluarea FX și **Descompunerea exactă Snowball (`r - g`, sold primar, reevaluare FX, SFA)** cu eroare numerică maximă `1.55e-14 pp PIB`, plus praguri DSA (`60%`, `70%`, `GFN > 15%`, `Nexus > 28.5%`).
- [integrated_solver.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/integrated_solver.py): Motorul cuplat cu buclă de feedback macro-fiscal și relaxare amortizată (`omega = 0.65`, toleranță `1e-3` mil. RON).

---

## 3. Rezultate Baseline Cuplate (2024–2031)

### 3.1 Puntea Cash–ESA, Sold Structural (CAB) și Regula PBSNTM / EDP

| An | Sold Cash (% PIB) | Wedge Cash–ESA (% PIB) | Sold ESA B.9 (% PIB) | CAB (% PIB) | Creștere Chelt. Nete (%) | Plafon EDP (%) | Deviație Anuală EDP (% PIB) | Deviație Cumulată EDP (% PIB) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **2024** | -8.64 | -0.51 | **-9.15** | -8.67 | +14.30 | 14.3 | 0.00 | 0.00 |
| **2025** | -7.57 | -0.19 | **-7.76** | -7.24 | +1.32 | 2.8 | -0.53 | -0.53 |
| **2026** | -5.77 | -0.34 | **-6.11** | -4.59 | -2.51 | 2.6 | -1.74 | -2.23 |
| **2027** | -5.10 | -0.39 | **-5.49** | -3.72 | +3.34 | 4.6 | -0.41 | -2.50 |
| **2028** | -4.83 | -0.40 | **-5.24** | -3.54 | +4.12 | 4.4 | -0.09 | -2.43 |
| **2029** | -4.46 | -0.39 | **-4.84** | -3.15 | +3.50 | 4.2 | -0.22 | -2.51 |
| **2030** | -4.16 | -0.36 | **-4.52** | -2.93 | +3.08 | 4.0 | -0.28 | -2.66 |
| **2031** | -3.88 | -0.34 | **-4.22** | -2.70 | +2.91 | 3.8 | -0.27 | -2.80 |

### 3.2 Necesarul de Finanțare (GFN), Structura Emisiunilor, Piețe și Nexus (2026–2031)

| Indicator | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **GFN Total (mld. RON)** | **259.46** | **249.11** | **271.21** | **284.38** | **297.35** | **322.13** |
| **GFN (% PIB)** | **12.44** | **11.19** | **11.42** | **11.30** | **11.19** | **11.54** |
| - Rambursări totale principal (mld. RON) | 149.53 | 133.52 | 154.44 | 170.64 | 185.41 | 212.23 |
| - Variație buffer Trezorerie (mld. RON) | -10.44 | +2.00 | +2.00 | +1.50 | +1.50 | +1.50 |
| - *Stoc buffer final / acoperire (luni GFN)* | 25.56 (1.18) | 27.56 (1.33) | 29.56 (1.31) | 31.06 (1.31) | 32.56 (1.31) | 34.06 (1.27) |
| **Canale de finanțare (`sum = GFN`):** | | | | | | |
| 1. Împrumuturi concesionale UE (`PNRR + SAFE`, mld. RON) | 29.50 | 23.00 | 22.00 | 18.00 | 12.00 | 6.00 |
| 2. Retail `Tezaur + Fidelis` (mld. RON) | 38.00 | 40.00 | 41.00 | 42.00 | 42.00 | 42.00 |
| 3. Certificate Trezorerie RON 1Y (mld. RON) | 26.87 | 26.06 | 29.15 | 31.41 | 34.07 | 38.38 |
| 4. Titluri de Stat Benchmark RON (mld. RON) | 95.98 | 93.06 | 104.10 | 112.19 | 121.67 | 137.06 |
| 5. Eurobonduri EUR + USD (mld. RON / *mld. EUR*) | 69.10 (*13.24*) | 67.00 (*12.45*) | 74.95 (*13.65*) | 80.78 (*14.42*) | 87.60 (*15.42*) | 98.69 (*17.16*) |
| **Condiții de piață & Nexus:** | | | | | | |
| - Spread `ASW 10Y EUR` (bps) / `CDS 5Y` (bps) | 306.5 / 152.6 | 276.5 / 148.5 | 266.5 / 146.7 | 261.1 / 143.7 | 256.6 / 141.7 | 255.2 / 142.2 |
| - Randament `RO 10Y RON` / `EUR` / `USD` (%) | 7.45 / 6.41 / 7.15 | 6.50 / 5.92 / 6.60 | 6.12 / 5.67 / 6.27 | 6.01 / 5.56 / 6.12 | 5.97 / 5.52 / 6.03 | 5.95 / 5.50 / 6.02 |
| - Dobânzi cash endogene `DOBANZI` (mld. RON) | **65.65** | **73.44** | **83.73** | **92.01** | **101.58** | **110.13** |
| - Cerere netă Pilon II (mld. RON) | 14.80 | 15.61 | 16.62 | 17.66 | 18.55 | 19.43 |
| - Expunere bănci ex-P2 (% active bancare) | 27.70% | 26.63% | 26.08% | 25.66% | 25.20% | 24.24% |

*(Notă: Emisiunile de Eurobonduri urcă peste reperul de `14 mld. EUR/an` în perioada 2029–2031, iar acoperirea buffer-ului Trezoreriei de `1.18–1.33` luni GFN rămâne sub ținta prudențială de `2.0` luni fără reconstrucție suplimentară.)*

### 3.3 Dinamica Datoriei EDP și Descompunerea Snowball (`2025–2031`)

Din [phase4_financing_and_debt_2026_2031.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase4_financing_and_debt_2026_2031.csv) (`DEBT_DECOMP_DIFF = 0.0` pe întreg orizontul):

| An | Datorie EDP (mld. RON) | Datorie EDP (% PIB) | Δ Datorie (pp PIB) | Contribuție Sold Primar (pp) | Efect Snowball `r - g` (pp) | Reevaluare FX (pp) | Ajustare Stoc-Flux SFA (pp) | Rată Efectivă Dobândă `r` (%) | `r - g` (pp) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **2025** | 1,137.59 | **58.94** | +4.36 | +4.95 | -1.78 | 0.00 | +1.19 | 5.63% | -3.56 |
| **2026** | 1,268.64 | **60.81** | +1.86 | +2.85 | -1.15 | +1.01 | -0.84 | 5.99% | -2.11 |
| **2027** | 1,405.47 | **63.11** | +2.30 | +2.06 | -0.42 | +0.95 | -0.30 | 6.01% | -0.74 |
| **2028** | 1,538.19 | **64.77** | +1.66 | +1.58 | -0.28 | +0.67 | -0.32 | 6.18% | -0.47 |
| **2029** | 1,668.93 | **66.29** | +1.53 | +1.06 | **+0.12** | +0.68 | -0.33 | 6.20% | **+0.20** |
| **2030** | 1,793.87 | **67.49** | +1.20 | +0.56 | **+0.46** | +0.49 | -0.31 | 6.31% | **+0.73** |
| **2031** | 1,915.64 | **68.60** | +1.11 | +0.14 | **+0.83** | +0.43 | -0.29 | 6.36% | **+1.30** |

---

## 4. Scenarii de Stres și Analiza Feedback-ului Macro-Fiscal (`2026–2031`)

Din [phase4_summary.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase4_summary.json) (toate cele 7 rulări au convers în 20–22 iterații):

| Scenariu (din 2027, excepție UE din 2026) | Sold ESA 2027 (% PIB) | Sold ESA 2031 (% PIB) | Datorie EDP 2031 (% PIB) | Dobânzi 2031 (mld. RON) | Spread ASW 2027 (bps) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Baseline cuplat** | **-5.49** | **-4.22** | **68.60** | **110.13** | **276.5** |
| **Indexare pensii L360 completă (`statutory_l360`)** | -5.68 | -4.91 | **70.58** *(>70%)* | 114.66 | 279.2 |
| **Șoc spread suveran `+150 bps` (2027–2031)** | -5.56 | -4.92 | **70.42** *(>70%)* | **129.49** | **427.6** |
| **Depreciere curs `EUR/RON +10%` (2027–2031)** | -5.63 | -4.47 | **72.21** *(>70%)* | 116.73 | 288.1 |
| **Tăiere fonduri UE `-20%` (fără feedback macro)** | -5.31 | -4.09 | 67.66 | 108.60 | 272.9 |
| **Tăiere fonduri UE `-20%` (cu feedback macro)** | -5.53 | -4.36 | **69.67** | 110.47 | 277.5 |
| **Consolidare TVA `+1 pp` din 2027 (`21% → 22%`)** | -5.20 | -3.87 | **67.33** | 107.38 | 272.5 |

**Concluzii cheie din testele de stres:**
1. **Pragul critic de `70% PIB`:** Baseline-ul ajunge la `68.60% PIB`, lăsând o marjă de doar `1.40 pp` sub pragul de risc ridicat (`70%`). Fie revenirea la indexarea L360 (`70.58%`), fie un șoc persistent de spread de `+150 bps` (`70.42%`), fie o depreciere a cursului cu `10%` (`72.21%`) împing datoria României peste **`70% PIB`** până în 2031.
2. **Vulnerabilitatea valutară (`~54–56%` datorie în valută):** O depreciere de `10%` a cursului `EUR/RON` adaugă imediat peste `3.3 pp PIB` la stocul datoriei (reevaluarea stocului existent EUR/USD), crescând inclusiv dobânzile cu `+6.6 mld. RON/an` în 2031.
3. **Amplificarea prin spread (`+150 bps`):** Un șoc permanent de `+150 bps` costă bugetul `+19.4 mld. RON/an` în dobânzi până în 2031 și adâncește deficitul ESA cu `+0.70 pp PIB`, ilustrând clar sensibilitatea dobânzilor la refinanțarea GFN de `~11.2–11.5% PIB/an`.

---

## 5. Verificare și Pregătire pentru Faza 5

Toate cele 5 suite de testare automată au trecut integral (`exit code 0`):
- [test_phase1_accounting.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1_accounting.py), [test_phase1b_integration.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1b_integration.py), [test_phase2_calibration.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase2_calibration.py), [test_phase3_bgc_core.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase3_bgc_core.py) (`6/6`), și [test_phase4_integrated.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase4_integrated.py) (`5/5` — convergență în punct fix, ancore EDP 2024–2025, identități GFN și Snowball `< 1e-6`, monotonicitatea doom-loop/FX/L360/TVA și canalul de feedback macro).

**Pregătire Faza 5:** Sistemul cuplat este pregătit pentru motorul **Monte Carlo (Cholesky 5-variabile pe `N = 500–1,000` traiectorii)**, proiectarea **pachetelor optime de consolidare fiscală** pentru atingerea țintei **`2.8% PIB` ESA în 2031** (inclusiv comparația consolidare pe venituri vs. cheltuieli vs. mixt), generarea **fan-chart-urilor** și compilarea **Raportului Final PDF/HTML** al întregului proiect.
