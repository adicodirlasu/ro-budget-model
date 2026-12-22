# Raport Faza 3 — Nucleul Contabil BGC, Fonduri UE și Proiecția Baseline 2024–2031

**Proiect:** Model de Forecast, Finanțare și Analiză a Scenariilor pentru Bugetul General Consolidat (BGC) al României  
**Faza:** 3 (Implementarea Modulelor 2, 3, 4 și a motorului contabil unificat `bgc_engine.py`)  
**Stadiu:** Finalizat și validat integral (`4/4` suite de teste trecute: Fazele 1, 1b, 2 și 3)

---

## 1. Rezumat Executiv

Faza 3 implementează nucleul contabil și structural complet al modelului de forecast al BGC pe bază cash (Modulele 2, 3 și 4), reconciliat la nivel de **0.0 mld. RON eroare contabilă** cu execuția istorică 2024–2025 și cu execuția cumulată pe 10 luni din 2026 (`2026-01..2026-10`).

Constatările-cheie ale rulării baseline **2024–2031** (ancorată pe scenariul macro CNSP `2026-10` și pachetele fiscale 2025–2026):
1. **Validare in-sample / 1-step-ahead (`2024 → 2025`):** Pornind exclusiv din baza 2024 și folosind macro realizat 2025 + regulile fiscale/pensionistice legiferate, modelul prognozează veniturile totale 2025 cu o eroare de **`+1.52%`** (`+0.52 pp PIB`), cheltuielile totale cu **`+0.10%`** (`+0.04 pp PIB`) și soldul cash 2025 la `-7.09% PIB` față de `-7.57% PIB` realizat (`+0.48 pp PIB`).
2. **Convergență structurală 2026 față de nowcast-ul sezonier 10L (`nowcast_2026_from_10m.csv`):** Proiecția structurală pentru 2026 (`Venituri = 725.97 mld. RON`, `Cheltuieli = 846.52 mld. RON`, `Sold = -120.55 mld. RON`, adică **`-5.78% PIB`**) se aliniază la **`-1.00%` / `-1.13%` / `-1.91%`** (`2.34 mld. RON`) față de extrapolarea pur sezonieră pe 10 luni (`-122.90 mld. RON`). Pe linii individuale, erorile față de nowcast-ul 10L sunt sub `1%` pentru TVA (`+0.35%`), Accize (`-0.10%`), Contribuții (`-0.63%`), Impozit pe venit (`-0.03%`), Personal (`+0.01%`) și Asistență socială (`+0.40%`).
3. **Traiectoria baseline a deficitului (`2024–2031`):** Sub menținerea regulilor de disciplină PBSNTM (`capped_pbsntm` pentru pensii după înghețarea VPR la 81 RON în 2025–2026 și plafonarea cheltuielilor de personal), deficitul cash BGC scade de la **`-8.64% PIB`** (2024) și **`-7.57% PIB`** (2025) la **`-5.78% PIB`** (2026), **`-5.06% PIB`** (2027), **`-4.63% PIB`** (2028), **`-4.16% PIB`** (2029), **`-3.68% PIB`** (2030) și **`-3.27% PIB`** în 2031. Soldul primar devine ușor pozitiv în 2031 (`+0.06% PIB`), însă **rămâne un ecart de ~0.47 pp PIB față de ținta ESA de `2.8% PIB` din PBSNTM**, motivând explicit simulările de consolidare și feedback datorie–dobânzi din Faza 4.
4. **Impactul strict al fondurilor UE și împrumuturilor concesionale:** În 2026, impactul net al fondurilor UE asupra deficitului cash atinge maximul ciclului (`-2.20% PIB`, respectiv `-45.95 mld. RON`), determinat în principal de execuția pe împrumuturi PNRR (`20.50 mld. RON`) și debutul planului SAFE (`9.00 mld. RON`), plus cofinanțarea și decalajele de rambursare aferente granturilor.

---

## 2. Arhitectura Implementată în Faza 3

### 2.1 Fișiere de Configurare Baseline (`config/`)
- [macro_baseline.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/macro_baseline.yaml): Seria anuală 2024–2031 sincronizată 2024–2029 cu prognoza CNSP (`2026-10`, [cnsp_latest_vintage.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/cnsp_latest_vintage.csv)), armonizată pe PIB-ul nominal realizat 2024–2025 din [master_annual_panel_2006_2025.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/master_annual_panel_2006_2025.csv) și extinsă convergent pe 2030–2031 spre creșterea potențială PBSNTM (`~2.2%–2.3%` real, deflator `2.8%–3.2%`).
- [expenditure_rules.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/expenditure_rules.yaml): Regulile structurale pe categorii economice (personal: dinamică posturi × salariu; bunuri și servicii: IPC × volum real; asistență socială: descompusă în `68%` pensii — cu comutator `capped_pbsntm` vs `statutory_l360` și factor demografic `POP_65_PLUS` din [demographics_cohorts_2022_2045.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/demographics_cohorts_2022_2045.csv) — și `32%` alte prestații; subvenții; capital național; alte transferuri și alte cheltuieli), plus traiectoria provizorie de dobânzi pentru Faza 3 (`65.84 mld. RON` în 2026 → `93.00 mld. RON` în 2031), ce va fi înlocuită endogen în Faza 4.
- [eu_funds.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/eu_funds.yaml): Calendarul 2024–2031 separat strict între **granturi Coeziune/FEN**, **granturi PNRR**, **împrumuturi PNRR** și **împrumuturi SAFE** (debut 2026-09).

### 2.2 Module Python (`src/models/`)
- [eu_funds.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/eu_funds.py) — `project_eu_funds(...)`: Implementează regula contabilă strictă prin care granturile rambursate intră simetric în venituri și cheltuieli (impact neutru asupra deficitului pe cota rambursată), în timp ce cofinanțarea națională și cheltuielile finanțate prin împrumuturi (`UE_PNRR_LOAN_EXP`, `SAFE_LOAN_EXP`) intră exclusiv pe partea de cheltuieli (impact 1:1 asupra deficitului).
- [revenues.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/revenues.py) — `project_revenues(...)`: Proiectează cele 11 fluxuri reciproc exclusive care însumează exact `VENITURI` (inclusiv `TVA` pe baza calibrată `0.75*Consum_Privat + 0.25*FBCF` și cota efectivă ponderată 19% → 21%/11%, `CONTRIBUTII` și `IMPOZIT_VENIT` pe fondul de salarii, `IMPOZIT_PROFIT` cu structura de lag distribuit `t / t-1` și eliminarea IMCA în 2027, `ACCIZE`, `PROPRIETATE`, `ALTE_FISCALE`, `VEN_NEFISCALE`, plus fluxurile UE/capital). Expune pârghii directe pentru scenarii (`vat_standard_pp`, `vat_gap_reduction_pp`, `cit_rate_pp`, `pit_rate_pp`, `keep_imca_2027`, `dividend_rate_pp`).
- [expenditures.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/expenditures.py) — `project_expenditures(...)`: Proiectează cele 12 fluxuri reciproc exclusive care însumează exact `CHELTUIELI`, incluzând `interest_override` pregătit pentru cuplarea endogenă din Faza 4 și comutatorul `pension_mode` (`capped_pbsntm` vs `statutory_l360`).
- [bgc_engine.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/models/bgc_engine.py): Motorul principal (`run_bgc_projection`, `run_insample_validation`, `build_monthly_path_2026_2027`) care garantează identitățile contabile verticale și orizontale fără reziduu neexplicat (`REV_IDENTITY_DIFF = 0.0`, `EXP_IDENTITY_DIFF = 0.0`, `SOLD_IDENTITY_DIFF = 0.0`).

---

## 3. Diagnostic și Validare In-Sample (`2024 → 2025` și `2026 10L`)

### 3.1 Reconcilierea exactă 2024–2025 și testul 1-step-ahead (`2024 → 2025`)
Toate liniile istorice 2024 și 2025 din [phase3_baseline_annual_2024_2031.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase3_baseline_annual_2024_2031.csv) reproduc identic valorile oficiale MF din [bgc_annual_cash.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/bgc_annual_cash.csv) (`eroare < 1e-6` mil. RON).

În exercițiul structural 1-step-ahead din [phase3_insample_validation_2025.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase3_insample_validation_2025.csv) (prognoză 2025 din baza 2024, cu dobânzile și fluxurile UE 2025 menținute la nivelul realizat):

| Linie BGC | Realizat 2025 (mil. RON) | Prognoză model din 2024 (mil. RON) | Eroare (mil. RON) | Eroare (%) | Eroare (pp PIB) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **TVA** | 133,901.17 | 140,341.23 | +6,440.07 | +4.81% | +0.33 |
| **ACCIZE** | 48,320.03 | 49,572.78 | +1,252.75 | +2.59% | +0.06 |
| **IMPOZIT_PROFIT** | 41,011.58 | 40,831.02 | -180.56 | -0.44% | -0.01 |
| **IMPOZIT_VENIT** | 58,822.12 | 59,088.26 | +266.14 | +0.45% | +0.01 |
| **CONTRIBUTII** | 208,033.86 | 208,190.87 | +157.01 | +0.08% | +0.01 |
| **VEN_NEFISCALE** | 53,811.56 | 53,664.23 | -147.32 | -0.27% | -0.01 |
| **VENITURI TOTALE** | **662,698.17** | **672,745.15** | **+10,046.98** | **+1.52%** | **+0.52** |
| **PERSONAL** | 167,715.88 | 167,724.23 | +8.35 | +0.00% | +0.00 |
| **BUNURI_SERVICII** | 100,634.39 | 100,636.56 | +2.17 | +0.00% | +0.00 |
| **ASISTENTA_SOCIALA** | 250,878.86 | 251,650.49 | +771.63 | +0.31% | +0.04 |
| **CHELTUIELI TOTALE** | **808,731.41** | **809,513.95** | **+782.54** | **+0.10%** | **+0.04** |
| **SOLD CASH** | **-146,033.24** | **-136,768.80** | **+9,264.44** | **-6.34%** | **+0.48** |

**Atribuirea erorii 2025:** Diferența de `+0.48 pp PIB` la deficitul 2025 prognozat provine aproape integral din două surse fiscale exogene: (i) încasările efective de TVA 2025 (`+4.81%` sub predicția structurală, echivalent cu `+0.33 pp PIB`) ca urmare a decalajului de conformare și a anticipării cumpărăturilor înainte de majorarea cotei din august 2025, și (ii) `ALTE_FISCALE` (`+0.13 pp PIB`). Impozitele directe (`Profit`, `Venit`), `Contribuțiile` și cheltuielile primare prezintă erori sub `0.05 pp PIB`.

### 3.2 Verificarea încrucișată 2026: Model Structural vs. Nowcast Sezonier 10L
Din [phase3_summary.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase3_summary.json), modelul structural reproduce îndeaproape extrapolarea sezonieră pe primele 10 luni ale anului 2026:
- **Venituri 2026:** Model `725,971.2` vs. Nowcast 10L `733,307.5` mil. RON (`-1.00%`)
- **Cheltuieli 2026:** Model `846,522.6` vs. Nowcast 10L `856,203.4` mil. RON (`-1.13%`)
- **Sold Cash 2026:** Model `-120,551.4` vs. Nowcast 10L `-122,895.9` mil. RON (`+2,344.4` mil. RON, sau `0.11 pp PIB`)
- Diferențe sub `1%` pe componente majore: `TVA` (`+0.35%`), `ACCIZE` (`-0.10%`), `CONTRIBUTII` (`-0.63%`), `IMPOZIT_VENIT` (`-0.03%`), `PERSONAL` (`+0.01%`), `ASISTENTA_SOCIALA` (`+0.40%`), `DOBANZI` (`0.00%`).

---

## 4. Proiecția Baseline BGC 2024–2031

### 4.1 Agregate principale, Venituri și Cheltuieli (mld. RON)

| Indicator (mld. RON) | 2024 (R) | 2025 (R) | 2026 (P) | 2027 (P) | 2028 (P) | 2029 (P) | 2030 (P) | 2031 (P) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **PIB Nominal** | 1,767.52 | 1,929.93 | 2,086.30 | 2,227.00 | 2,375.00 | 2,517.50 | 2,657.82 | 2,792.34 |
| **VENITURI TOTALE** | **574.60** | **662.70** | **725.97** | **740.77** | **772.23** | **812.77** | **844.30** | **876.48** |
| - Venituri fiscale (`VEN_FISCALE`) | 291.71 | 323.13 | 368.84 | 391.82 | 415.79 | 439.11 | 461.59 | 483.52 |
|   - *TVA* | 120.95 | 133.90 | 163.08 | 174.21 | 184.93 | 195.44 | 205.91 | 216.17 |
|   - *Accize* | 46.33 | 48.32 | 49.66 | 52.65 | 55.30 | 57.58 | 59.77 | 61.90 |
|   - *Impozit pe profit* | 35.98 | 41.01 | 45.78 | 48.49 | 52.52 | 56.51 | 60.49 | 64.36 |
|   - *Impozit pe salarii și venit* | 49.04 | 58.82 | 63.23 | 66.55 | 70.64 | 74.84 | 78.41 | 81.92 |
|   - *Proprietate & Alte fiscale* | 39.41 | 41.08 | 47.09 | 49.92 | 52.40 | 54.75 | 57.02 | 59.18 |
| - Contribuții de asigurări | 189.51 | 208.03 | 220.81 | 232.95 | 246.50 | 260.37 | 272.14 | 283.70 |
| - Venituri nefiscale | 49.06 | 53.81 | 50.28 | 52.41 | 53.80 | 55.09 | 56.32 | 57.46 |
| - Granturi UE (Coeziune + PNRR) | 43.45 | 76.43 | 85.00 | 62.50 | 55.00 | 57.00 | 53.00 | 50.50 |
| - Venituri din capital & donații | 0.87 | 1.29 | 1.05 | 1.10 | 1.15 | 1.20 | 1.25 | 1.30 |
| **CHELTUIELI TOTALE** | **727.32** | **808.73** | **846.52** | **853.43** | **882.27** | **917.51** | **942.15** | **967.74** |
| - Cheltuieli de personal | 164.60 | 167.72 | 164.77 | 171.67 | 179.55 | 188.16 | 196.63 | 205.09 |
| - Bunuri și servicii | 93.66 | 100.63 | 109.63 | 115.25 | 120.24 | 125.09 | 129.75 | 134.33 |
| - Dobânzi (provizoriu Faza 3) | 36.28 | 50.50 | 65.84 | 72.50 | 79.00 | 84.50 | 89.00 | 93.00 |
| - Subvenții | 17.10 | 12.55 | 12.77 | 13.29 | 13.82 | 14.37 | 14.94 | 15.54 |
| - Asistență socială (`Pensii` + `Alte`) | 223.93 | 250.88 | 249.98 | 262.02 | 272.61 | 283.21 | 293.49 | 303.30 |
| - Cheltuieli de capital (naționale) | 65.19 | 67.10 | 60.50 | 65.34 | 70.24 | 74.81 | 79.30 | 83.66 |
| - Proiecte UE (FEN + PNRR Gr/Loan + SAFE) | 70.25 | 103.99 | 131.00 | 99.00 | 90.00 | 88.00 | 77.00 | 68.00 |
| - Alte transferuri & Alte cheltuieli net | 56.31 | 55.35 | 52.02 | 54.37 | 56.81 | 59.37 | 62.04 | 64.83 |
| **SOLD CASH BGC** | **-152.72** | **-146.03** | **-120.55** | **-112.66** | **-110.04** | **-104.73** | **-97.85** | **-91.27** |
| **SOLD PRIMAR** | **-116.44** | **-95.54** | **-54.71** | **-40.16** | **-31.04** | **-20.23** | **-8.85** | **+1.73** |

*(R = Realizat MF; P = Proiecție model; toate sumele se reconciliază exact fără reziduu.)*

### 4.2 Ponderi în PIB (`% PIB`) și Contribuția Fondurilor UE

| Indicator (% PIB) | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **VENITURI TOTALE** | **32.51** | **34.34** | **34.80** | **33.26** | **32.52** | **32.28** | **31.77** | **31.39** |
| - Venituri fiscale (`VEN_FISCALE`) | 16.50 | 16.74 | 17.68 | 17.59 | 17.51 | 17.44 | 17.37 | 17.32 |
| - TVA | 6.84 | 6.94 | 7.82 | 7.82 | 7.79 | 7.76 | 7.75 | 7.74 |
| - Contribuții sociale | 10.72 | 10.78 | 10.58 | 10.46 | 10.38 | 10.34 | 10.24 | 10.16 |
| - Granturi UE (venituri) | 2.46 | 3.96 | 4.07 | 2.81 | 2.32 | 2.26 | 1.99 | 1.81 |
| **CHELTUIELI TOTALE** | **41.15** | **41.90** | **40.58** | **38.32** | **37.15** | **36.45** | **35.45** | **34.66** |
| - Personal | 9.31 | 8.69 | 7.90 | 7.71 | 7.56 | 7.47 | 7.40 | 7.34 |
| - Bunuri și servicii | 5.30 | 5.21 | 5.25 | 5.18 | 5.06 | 4.97 | 4.88 | 4.81 |
| - Dobânzi | 2.05 | 2.62 | 3.16 | 3.26 | 3.33 | 3.36 | 3.35 | 3.33 |
| - Asistență socială | 12.67 | 13.00 | 11.98 | 11.77 | 11.48 | 11.25 | 11.04 | 10.86 |
| - Capital național + total UE | 7.66 | 8.87 | 9.18 | 7.38 | 6.75 | 6.47 | 5.88 | 5.44 |
| - Impact net UE asupra deficitului | -1.52 | -1.43 | -2.20 | -1.64 | -1.47 | -1.23 | -0.90 | -0.63 |
| **SOLD CASH BGC** | **-8.64** | **-7.57** | **-5.78** | **-5.06** | **-4.63** | **-4.16** | **-3.68** | **-3.27** |
| **SOLD PRIMAR** | **-6.59** | **-4.95** | **-2.62** | **-1.80** | **-1.31** | **-0.80** | **-0.33** | **+0.06** |

---

## 5. Traiectoria Lunară 2026–2027

Fișierul [phase3_baseline_monthly_2026_2027.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase3_baseline_monthly_2026_2027.csv) îmbină execuția efectivă din primele 10 luni ale anului 2026 (`2026-01..2026-10` din [bgc_monthly_cash.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/bgc_monthly_cash.csv), `Sold cumulat 10L = -81.88 mld. RON`) cu profilul sezonier 2022–2025 pentru lunile rămase (`2026-11`, `2026-12` și integral `2027-01..2027-12`):
- **Tranziția final de an 2026:** Lunile noiembrie și decembrie concentrează **-38.67 mld. RON** deficit (`-13.98 mld. RON` în `2026-11` și `-24.69 mld. RON` în `2026-12`), determinat sezonier de vârfurile de plăți pentru proiecte UE, bunuri/servicii și investiții de final de exercițiu bugetar, închizând exact la `-120,551.42 mil. RON`.
- **Reconciliere lunar–anual:** Suma celor 12 luni pentru fiecare linie și pentru sold egalează țintele anuale 2026 și 2027 la precizie `< 1e-10` mil. RON.

---

## 6. Analiza Preliminară de Sensibilitate pe Pârghiile de Politică Fiscală

| Scenariu (`SOLD CASH % PIB`) | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Baseline (`capped_pbsntm`)** | **-5.78** | **-5.06** | **-4.63** | **-4.16** | **-3.68** | **-3.27** |
| **Indexare pensii L360 completă din 2027 (`statutory_l360`)** | -5.78 | -5.27 | -5.17 | -4.75 | -4.30 | -3.91 |
| **Majorare TVA standard `+1 pp` din 2027 (`21% → 22%`)** | -5.78 | -4.76 | -4.34 | -3.86 | -3.39 | -2.97 |
| **Șoc absorbție UE `-20%` (Coeziune + PNRR)** | -5.42 | -4.89 | -4.52 | -4.06 | -3.59 | -3.19 |

Observații economice:
1. Revenirea integrală la formula de indexare a Legii 360/2023 din 2027 (`+7.3%` în 2027 și `+8.4%` în 2028 din inflația ridicată 2025–2026) lărgește deficitul cash cu **`+0.54 pp PIB` în 2028** și **`+0.64 pp PIB` în 2031**, împingând deficitul din 2031 spre `-3.91% PIB`.
2. O majorare de `+1 pp` a cotei standard de TVA din 2027 (`21% → 22%`) generează un câștig anual recurent de **`~0.30 pp PIB`**, coborând deficitul 2031 sub pragul de 3% (`-2.97% PIB`).
3. O contracție de `-20%` a absorbției UE (Coeziune și PNRR) reduce mecanic deficitul cash cu **`0.08–0.35 pp PIB`** prin economisirea cofinanțării naționale și a componentei de împrumut PNRR — însă în Faza 4, activarea **feedback-ului macroeconomic** (efect multiplicator asupra FBCF și PIB) va contrabalansa parțial această economisire cash prin reducerea bazei de venituri fiscale.

---

## 7. Verificare și Pregătire pentru Faza 4

Toate cele 4 suite de testare automată au fost rulate după ultima modificare și au trecut integral (`exit code 0`):
- [test_phase1_accounting.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1_accounting.py) — PASS
- [test_phase1b_integration.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1b_integration.py) — PASS
- [test_phase2_calibration.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase2_calibration.py) — PASS
- [test_phase3_bgc_core.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase3_bgc_core.py) — `6/6` teste PASS (identități contabile `< 1e-6`, neutralitate grant vs. impact 1:1 împrumut UE, acuratețe backcast 2025, comutatoare fiscale, interfață `interest_override` și reconciliere lunară 2026–2027).

**Pregătire interfață Faza 4:** Motorul `bgc_engine.py` acceptă deja `scenario_overrides={"interest_override": ..., "macro_override": ...}`, permițând cuplarea iterativă cu **Modulul 5 (Finanțarea Deficitului & GFN)**, **Modulul 6 (Dinamica Datoriei EDP & DSA cu dobândă endogenă)**, **Modulul 7 (Puntea Cash–ESA și Regula Cheltuielilor Nete PBSNTM)** și bucla de **Feedback Macro-Fiscal**.
