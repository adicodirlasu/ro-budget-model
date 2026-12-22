# Raport Final — Modelul Integrat de Forecast, Finanțare a Deficitului și Analiză a Scenariilor pentru Bugetul General Consolidat al României (2024–2031)

**Autor / Platformă:** Antigravity Quantitative Fiscal Engine  
**Orizont de proiecție:** 2024–2025 (Realizat MF / Eurostat), 2026–2031 (Proiecție Cuplată + Reconciliere Lunară 2026–2027)  
**Validare tehnică:** 6 suite automate de testare trecute integral (`Phase 1`, `1b`, `2`, `3`, `4`, `5` — erori contabile și de descompunere Snowball `< 1e-13`)

---

## 1. Sinteza Executivă și Concluziile Principale

Acest raport sintetizează construcția, calibrarea econometrică, validarea istorică și rezultatele complete ale **Modelului Integrat de Prognoză Bugetară și Sustenabilitate a Datoriei Publice a României** (8 module interconectate în punct fix). Modelul reconciliază integral execuția bugetară pe bază **cash** (MF BGC), puntea către standardul european **ESA 2010** (deficit B.9 și datorie brută EDP), **strategia de finanțare pe 5 canale** (GFN, spread-uri endogene, nexus bancar și absorbție Pilon II), **regula europeană a cheltuielilor primare nete (PBSNTM / EDP)**, bucla de **feedback macro-fiscal** și **simulările stochastice Monte Carlo (Cholesky 5-factori, N = 500 traiectorii)**.

### Cele 6 mesaje-cheie pentru decizia de politică fiscală și de trezorerie

1. **Stabilizarea din 2025–2026 nu elimină deficitul structural fără consolidare adițională în 2027–2031:** După corecția din 2025–2026 (susținută de pachetele fiscale OUG 156/2024 și Legea 141/2025 și înghețarea VPR/salariilor publice în 2026), deficitul cash coboară de la **-8.64% PIB** (2024) și **-7.57% PIB** (2025) la **-5.77% PIB** în 2026 (**-6.11% PIB** în standard ESA B.9). Totuși, sub politici neschimbate (*S0_Baseline*), deficitul ESA se plafonează la **-4.22% PIB în 2031**, ratând ținta PBSNTM de **-2.80% PIB** cu **1.42 pp PIB**.
2. **Paradoxul Regulii Cheltuielilor Nete vs. Povara Dobânzilor Endogene:** Deși România respectă plafoanele de creștere a cheltuielilor primare nete **PBSNTM / EDP** pe orizontul 2027–2031 (+2.91%..+4.12% față de plafonul 3.8%..4.6%), cheltuielile cu dobânzile (*excluse* din regula cheltuielilor nete) urcă de la **50.50 mld. RON** (2.62% PIB) în 2025 și **65.65 mld. RON** (3.15% PIB) în 2026 la **110.13 mld. RON (3.94% PIB)** în 2031, menținând deficitul total peste 4% PIB.
3. **Inversarea diferențialului *r - g* împinge datoria spre 68.60% PIB în Baseline (risc de >70% de 43.2%):** Datoria brută EDP depășește pragul de 60% încă din 2026 (**60.81% PIB**) și ajunge la **68.60% PIB (1,915.6 mld. RON)** în 2031, deoarece rata efectivă a dobânzii depășește creșterea nominală a PIB începând cu 2029 (*r - g = +1.30 pp* în 2031). Simulările Monte Carlo arată o probabilitate de **82.8%** ca datoria din 2031 să rămână peste 60% PIB și de **43.2%** să depășească pragul critic de **70% PIB** (*cu 23.8% peste 75% PIB*).
4. **Necesarul Brut de Finanțare (GFN) și presiunea pe piața externă:** GFN oscilează între **249.1 mld. RON (11.19% PIB)** în 2027 și **322.1 mld. RON (11.54% PIB)** în 2031. După încheierea tranșelor concesionale PNRR/SAFE după 2029, emisiunile necesare de Eurobonduri urcă de la **12.45 mld. EUR** (2027) spre **15.42–17.16 mld. EUR/an** în 2030–2031. Expunerea băncilor comerciale ex-Pilon II scade treptat de la **27.70%** (2026) la **24.24%** (2031) datorită absorbției instituționale a Pilonului II (**14.8 → 19.4 mld. RON/an**), însă urcă spre **29.65%** (peste reperul prudențial de 28.5%) în scenariul de downgrade suveran.
5. **Pachetul Mixt PBSNTM (*S1_PBSNTM_Mixt_28*) atinge ținta de -2.80% PIB și inversează panta datoriei:** Combinarea creșterii colectării TVA (reducere gap -0.7 pp/an în 2027–2029), +1 pp TVA standard din 2027 (21% → 22%), menținerea IMCA și disciplina pe personal/bunuri aduce deficitul ESA 2031 exact la **-2.80% PIB**, reduce datoria mediană din 2031 cu **5.32 pp PIB** (mediană Monte Carlo **63.29%** cu vârf în 2029 la 63.91% și traiectorie descendentă ulterior), înjumătățește probabilitatea depășirii pragului de 70% PIB (**de la 43.2% la 22.2%**) și economisește **8.3 mld. RON/an** la dobânzi în 2031, cu un cost mediu de creștere reală de doar **-0.15 pp/an** (2.14% vs 1.99%).
6. **Riscurile de derapaj, stagflație și absorbție redusă a fondurilor UE:** Revenirea integrală la indexarea pensiilor L360 cu derive salariale (*S4*) urcă datoria la **72.11% PIB**; un șoc de stagflație (*S5*) o duce la **71.81%**, iar un downgrade (*S6*) la **75.28% PIB** (dobânzi 148.3 mld. RON). O tăiere cu 20–25% a fondurilor UE (*S7*) **agravează**, nu îmbunătățește, sustenabilitatea odată activat feedback-ul macro (datoria crește la **69.90% PIB** prin contracția FBCF și a bazei fiscale).

---

## 2. Arhitectura Modelului și Calibrarea Empirică (Fazele 1–2)

Modelul integrează 54+ serii istorice și prognoze oficiale (MF Execuții BGC 2006–2026-10, Detalii BGC, CNSP 2026-10, Eurostat EDP/ESA/COFOG 1995–2026-Q2, AMECO, BNR, ASF Pilon II, CNPP Pensii, INS Demografie 2022–2045 și MFP Serviciul Datoriei august 2026):

| Componentă / Modul | Metodologie și Parametri Calibrați | Fișier / Sursă |
| :--- | :--- | :--- |
| **Modul 1 (Macro & Demografie)** | Scenariu CNSP `2026-10` (2024–2029) + convergență PBSNTM 2030–2031; cohorte INS `POP_65_PLUS`; buclă multiplicatori (`0.85/0.25` Capex/UE, `0.50/0.15` Curent, `-0.35/-0.10` Taxe) | `config/macro_baseline.yaml` |
| **Modul 2 (Venituri Cash)** | Elasticități structurale calibrate (2010–2025): `TVA = 0.974` (bază `0.75·C + 0.25·FBCF`), `Contribuții = 0.90`, `Venit = 0.95`, `Profit = 1.25` (lag distribuit `t=1.482, t-1=0.205`), `Accize = 0.45`, `Nefiscale = 0.40`; rate efective TVA 19%→21%/11% | `config/calibrated_parameters.yaml`, `src/models/revenues.py` |
| **Modul 3 (Cheltuieli Cash)** | `Personal` (posturi × salariu), `Bunuri & Servicii` (IPC × volum), `Asistență socială` (`68%` pensii L360 cu comutator `capped_pbsntm` vs `statutory_l360` + `32%` alte prestații), `Capital`, `Subvenții`, `Dobânzi` endogene | `config/expenditure_rules.yaml`, `src/models/expenditures.py` |
| **Modul 4 (Fonduri UE & SAFE)** | Separare strictă: **Granturi FEN/PNRR** (simetric în Venituri și Cheltuieli; cofinanțarea afectează deficitul) vs. **Împrumuturi PNRR & SAFE** (exclusiv în Cheltuieli → impact 1:1 asupra deficitului) | `config/eu_funds.yaml`, `src/models/eu_funds.py` |
| **Modul 5 (Finanțare & Spread-uri)** | Cohort tracking 5 canale (`EU Concesional 15Y`, `Retail 3Y`, `T-Bills 1Y`, `Titluri RON 5Y`, `Eurobond EUR/USD 9Y`); ecuație `ASW 10Y EUR` (`R² = 0.845`, `+2.96 bps/pp datorie`, `+11.50 bps/pp deficit`); nexus bănci–Pilon II | `config/financing_and_debt.yaml`, `src/models/financing.py` |
| **Modul 6 (Datorie EDP & DSA)** | Dinamică pe stocuri `RON/EUR/USD`, reevaluare FX și descompunere **Snowball** (`r - g`, sold primar, FX, SFA) la precizie `< 1e-13 pp PIB` | `src/models/debt_dsa.py` |
| **Modul 7 (Punte Cash–ESA & PBSNTM)** | Reconciliere B.9 / D.41, `CAB` (semi-elasticitate Mourre `0.36`), cheltuieli primare nete ajustate cu `DRM` și monitorizare Cont Control (`0.3%` / `0.6%` PIB) | `src/models/esa_bridge_and_rules.py` |
| **Modul 8 (Scenarii & Monte Carlo)** | Solver în punct fix (`integrated_solver.py`) + 8 scenarii deterministe + Tornado 8 pârghii + Cholesky 5-variabile (`N = 500` traiectorii, 61 trimestre calibrare) | `src/models/scenarios.py`, `src/models/monte_carlo.py` |

### Validarea In-Sample (`2024 → 2025`) și Reconcilierea `2026`
- **Reconciliere istorică 2024–2025:** Erori contabile identice `0.000` mil. RON față de seriile oficiale MF BGC și Eurostat EDP (`B.9 = -161.73 / -149.73 mld. RON`, `Datorie EDP = 964.81 / 1,137.59 mld. RON`).
- **Testul structural 1-step-ahead (`2024 → 2025`):** Venituri `+1.52%` (`+0.52 pp PIB`), Cheltuieli `+0.10%` (`+0.04 pp PIB`), Sold cash `+0.48 pp PIB` (`-7.09%` prognozat vs `-7.57%` realizat).
- **Convergență 2026 vs. Nowcast Sezonier 10L:** Sold cash 2026 modelat la `-120.37 mld. RON` (`-5.77% PIB`), la ~`2.5 mld. RON` de extrapolarea sezonieră 10L (`-122.90 mld. RON`), iar dobânda endogenă (`65.65 mld. RON`) diferă cu doar `-0.28%` de nowcast (`65.84 mld. RON`).

---

## 3. Traiectoria Baseline Cuplată a Finanțelor Publice (2024–2031)

| Indicator (`% PIB`, cu excepția celor marcați) | 2024 (R) | 2025 (R) | 2026 (P) | 2027 (P) | 2028 (P) | 2029 (P) | 2030 (P) | 2031 (P) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **PIB Nominal (mld. RON)** | 1,767.5 | 1,929.9 | 2,086.3 | 2,227.0 | 2,375.0 | 2,517.5 | 2,657.8 | 2,792.3 |
| **Creștere PIB real (%)** | +1.10 | +0.80 | -0.40 | +1.70 | +2.40 | +2.10 | +2.30 | +2.20 |
| **Venituri Totale Cash (% PIB)** | 32.51 | 34.34 | 34.80 | 33.26 | 32.52 | 32.28 | 31.77 | 31.39 |
| **Cheltuieli Totale Cash (% PIB)** | 41.15 | 41.90 | 40.57 | 38.36 | 37.35 | 36.74 | 35.93 | 35.27 |
| — din care: *Dobânzi cash (mld. RON)* | *36.28* | *50.50* | *65.65* | *73.44* | *83.73* | *92.01* | *101.58* | *110.13* |
| **Sold Cash BGC (% PIB)** | **-8.64** | **-7.57** | **-5.77** | **-5.10** | **-4.83** | **-4.46** | **-4.16** | **-3.88** |
| **Sold ESA 2010 B.9 (% PIB)** | **-9.15** | **-7.76** | **-6.11** | **-5.49** | **-5.24** | **-4.84** | **-4.52** | **-4.22** |
| **Sold Structural CAB (% PIB)** | -8.67 | -7.24 | -4.59 | -3.72 | -3.54 | -3.15 | -2.93 | -2.70 |
| **Creștere Chelt. Nete / Plafon EDP (%)** | 14.3 / 14.3 | 1.32 / 2.8 | -2.51 / 2.6 | 3.34 / 4.6 | 4.12 / 4.4 | 3.50 / 4.2 | 3.08 / 4.0 | 2.91 / 3.8 |
| **GFN Total (mld. RON / *% PIB*)** | — | — | 259.5 (*12.4*) | 249.1 (*11.2*) | 271.2 (*11.4*) | 284.4 (*11.3*) | 297.4 (*11.2*) | 322.1 (*11.5*) |
| **Emisiuni Eurobond (mld. EUR)** | — | — | 13.24 | 12.45 | 13.65 | 14.42 | 15.42 | 17.16 |
| **Spread ASW 10Y EUR (bps)** | — | — | 306.5 | 276.5 | 266.5 | 261.1 | 256.6 | 255.2 |
| **Randament RO 10Y RON / EUR (%)** | — | — | 7.45 / 6.41 | 6.50 / 5.92 | 6.12 / 5.67 | 6.01 / 5.56 | 5.97 / 5.52 | 5.95 / 5.50 |
| **Bănci ex-Pilon II (% active)** | — | — | 27.70 | 26.63 | 26.08 | 25.66 | 25.20 | 24.24 |
| **Datorie Brută EDP (mld. RON)** | 964.8 | 1,137.6 | 1,268.6 | 1,405.5 | 1,538.2 | 1,668.9 | 1,793.9 | 1,915.6 |
| **Datorie Brută EDP (% PIB)** | **54.59** | **58.94** | **60.81** | **63.11** | **64.77** | **66.29** | **67.49** | **68.60** |
| **Diferențial *r - g* (pp)** | — | -3.56 | -2.11 | -0.74 | -0.47 | **+0.20** | **+0.73** | **+1.30** |

[[CHART_4_GFN_MIX]]

---

## 4. Analiza Comparativă a celor 8 Scenarii și a Căilor spre Ținta de 2.8% PIB

Tabelul comparativ de mai jos prezintă toate cele **8 scenarii cuplate** (inclusiv bucla de feedback macro-fiscal) rulate pe orizontul 2024–2031:

| ID Scenariu | Descriere | ESA B.9 2027 (% PIB) | ESA B.9 2031 (% PIB) | CAB 2031 (% PIB) | Datorie EDP 2031 (% PIB) | GFN 2031 (% PIB) | Dobânzi 2031 (mld. RON) | Creștere PIB Medie 27–31 (%) | Deficit ESA Cumulat 26–31 (mld. RON) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **S0_Baseline** | Politici curente (`capped_pbsntm`) | -5.49 | -4.22 | -2.70 | 68.60 | 11.54 | 110.13 | 2.14 | -734.06 |
| **S1_PBSNTM_Mixt_28** | **Consolidare Mixtă (-2.8% PIB ESA)** | **-4.96** | **-2.80** | **-1.00** | **64.66** | **10.02** | **101.83** | **1.99** | **-601.26** |
| **S2_Consolidare_Venituri** | TVA +2pp, Profit +0.5pp, Gap TVA | -4.53 | -2.87 | -1.14 | **63.78** | 10.07 | **100.17** | 2.03 | **-581.30** |
| **S3_Consolidare_Cheltuieli** | Personal, Bunuri, Pensii (-1pp VPR) | -5.25 | -2.89 | -1.06 | 65.68 | 10.14 | 103.77 | 1.97 | -627.88 |
| **S4_Derapaj_L360_Social** | Indexare L360 integral + salarii +6.5% | -5.85 | -5.52 | -4.29 | **72.11** | 12.90 | 118.30 | 2.30 | -859.35 |
| **S5_Stagflatie_Recesiune** | -2pp PIB 2027, +2.5pp IPC, +5% FX, +100bps | -5.73 | -4.97 | -2.34 | **71.81** | 12.41 | 129.28 | 1.53 | -804.33 |
| **S6_Downgrade_Junk** | +225bps spread, +10% FX, șoc Retail | -5.79 | -5.64 | -3.71 | **75.28** | 12.80 | **148.27** | 1.92 | -848.54 |
| **S7_EU_Absorbtie_Minus_25** | Tăiere fonduri UE -25% (cu feedback) | -5.54 | -4.39 | -2.58 | **69.90** | 11.86 | 110.54 | 2.25 | -732.60 |

[[CHART_1_SCENARIOS_ESA]]

### Compararea celor 3 strategii de atingere a țintei ESA `-2.8% PIB` în 2031
- **Consolidarea exclusiv pe venituri (*S2*, `-2.87%`)** realizează reducerea cea mai rapidă a datoriei (`63.78% PIB`, `-581.3 mld. RON` deficit cumulat) datorită front-loading-ului fiscal din 2027 (`-4.53% PIB`), însă necesită ridicarea cotei standard TVA la **23%** și majorări suplimentare pe profit/dividende, cu risc ridicat de presiune inflaționistă și rezistență politică.
- **Consolidarea exclusiv pe cheltuieli (*S3*, `-2.89%`)** comprimă cel mai puțin ritmul PIB pe termen scurt (`1.97%` medie), dar solicită cinci ani consecutivi de contracție reală severă pe personal (`-0.9%` posturi, `+2.4%/+3.4%` salarii), bunuri/servicii și indexare a pensiilor sub inflație.
- **Pachetul Mixt PBSNTM (*S1*, `-2.80%`)** oferă **echilibrul optim**: combină creșterea colectării TVA (`-0.7 pp/an` din gap în 2027–2029), o ajustare limitată de `+1 pp` TVA standard (21% → 22%), păstrarea IMCA și o ajustare moderată a cheltuielilor curente (`-0.6%` posturi și `+3.6%` salarii publice). Costul asupra creșterii medii a PIB (2027–2031) este de doar **-0.15 pp/an**, reducând datoria din 2031 la **64.66% PIB** și serviciul anual al dobânzilor la **101.83 mld. RON** (`-8.3 mld. RON` vs Baseline).

---

## 5. Matricea de Sensibilitate Tornado (Orizont 2031)

Analiza pe câte o singură pârghie (cu feedback macro activat) relevă ierarhia riscurilor pentru datoria publică și deficitul din 2031:

| Factor / Pârghie de Șoc | Δ ESA 2031 Advers (pp PIB) | Δ ESA 2031 Favorabil (pp PIB) | Δ Datorie 2031 Advers (pp PIB) | Δ Datorie 2031 Favorabil (pp PIB) | Amplitudine Datorie (pp PIB) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **1. Creștere PIB real (±1 pp/an, 2027–31)** | -1.64 | +1.52 | **+7.39** | **-6.86** | **14.26** |
| **2. Curs EUR/RON (±5%, 2027–31)** | -0.12 | +0.12 | **+1.80** | **-1.80** | **3.60** |
| **3. Pensii (L360 vs Plafonare -1 pp/an)** | -0.69 | +0.35 | **+1.98** | **-0.76** | **2.74** |
| **4. Cotă standard TVA (±1 pp din 2027)** | -0.36 | +0.35 | **+1.33** | **-1.28** | **2.61** |
| **5. Spread suveran ASW (±100 bps, 2027–31)** | -0.46 | +0.44 | **+1.20** | **-1.15** | **2.35** |
| **6. Conformare / Gap TVA (±1 pp/an, 2027–29)** | -0.37 | +0.36 | **+1.13** | **-1.08** | **2.21** |
| **7. Absorbție Fonduri UE (±20% cu feedback)** | -0.14 | +0.09 | **+1.06** | **-0.75** | **1.81** |
| **8. Salariu mediu public (±1 pp/an, 2027–31)** | -0.37 | +0.35 | **+0.81** | **-0.74** | **1.55** |

[[CHART_5_TORNADO]]

---

## 6. Analiza Stochastică Monte Carlo (Cholesky 5-Factori, N = 500)

Simulările Monte Carlo generează câte **500 de traiectorii stochastice corelate** (matrice Cholesky pe `[PIB real, IPC, EUR/RON, Randament RON 10Y, CDS 5Y]` cu persistență AR(1) `ρ = 0.30`, convergență `500/500` atât în Baseline, cât și în Consolidare Mixtă *S1*).

### 6.1 Probabilități de Risc și Compararea Distribuțiilor în 2031

| Metrică de Risc / Cuantilă (2031) | S0_Baseline (`N = 500`) | S1_PBSNTM_Mixt_28 (`N = 500`) | Impact Consolidare |
| :--- | ---: | ---: | ---: |
| **P(Datorie EDP 2031 > 60% PIB)** | **82.8%** | 65.6% | -17.2 pp |
| **P(Datorie EDP 2031 > 70% PIB)** *(Prag risc ridicat)* | **43.2%** | **22.2%** | **-21.0 pp (înjumătățire)** |
| **P(Datorie EDP 2031 > 75% PIB)** | **23.8%** | **10.6%** | -13.2 pp |
| **P(Deficit ESA 2031 ≤ 3.0% PIB)** *(Criteriu Maastricht)* | 24.8% | **58.6%** | **+33.8 pp** |
| **P(Deficit ESA 2031 ≤ 2.8% PIB)** *(Țintă PBSNTM)* | 21.0% | **56.0%** | **+35.0 pp** |
| **P(GFN maxim 2027–2031 > 15% PIB)** | 10.2% | **2.2%** | **-8.0 pp** |
| **Datorie EDP 2031 `[P10 ; Mediana P50 ; P90]` (% PIB)** | `[57.57 ; 68.61 ; 81.41]` | `[52.53 ; 63.29 ; 75.84]` | `-5.32 pp` la mediană |
| **Sold ESA 2031 `[P10 ; Mediana P50 ; P90]` (% PIB)** | `[-6.76 ; -4.22 ; -1.96]` | `[-4.97 ; -2.57 ; -0.39]` | `+1.65 pp` la mediană |

*(Notă metodologică: În *S1*, mediana MC a soldului ESA din 2031, `-2.57% PIB`, este ușor mai favorabilă decât traiectoria deterministă cu feedback complet, `-2.80% PIB`, deoarece inovațiile macro stochastice Cholesky sunt extrase în jurul traiectoriei CNSP neajustate cu micul efect de cerere al consolidării.)*

[[CHART_2_MC_DEBT]]

[[CHART_3_MC_ESA_GFN]]

---

## 7. Recomandări de Politică Fiscal-Bugetară și Administrare a Datoriei (2026–2031)

1. **Adoptarea rapidă a unui pachet echilibrat tip *S1* în bugetele 2027–2029 (~1.4 pp PIB consolidare netă):** Evitarea bazării exclusive pe regula netă a cheltuielilor primare ca „iluzie de conformitate” — întrucât dobânzile exogene regulii urcă spre **4% PIB** în 2031. Fără consolidare primară adițională, datoria mediană depășește 68% PIB cu risc de aproape 1 la 2 să treacă de 70% PIB.
2. **Digitalizare TVA +1 ajustare fiscală predictibilă > tăiere haotică de investiții:** Reducerea gap-ului de TVA cu `-0.7 pp/an` (prin consolidarea e-Factura, e-Transport și audit digital) și o singură corecție moderată a TVA standard (`+1 pp`) asigură cea mai mică contracție pe creșterea economică (`~2.0%` medie 2027–2031), protejând cofinanțarea fondurilor europene.
3. **Protejarea absolută a absorbției Coeziune 2021–2027 și finalizării PNRR/SAFE:** Tăierea fondurilor UE are efect pervers asupra datoriei publice din cauza multiplicatorului ridicat al FBCF (`0.85`). Prioritizarea proiectelor cu rată maximă de rambursare din granturi reduce direct impactul net UE asupra deficitului (de la `-2.20% PIB` în 2026 la `-0.63% PIB` în 2031).
4. **Management activ al riscului valutar și reconstruirea buffer-ului Trezoreriei:** Cu **54%–56% datorie denominată în valută** și necesar brut de Eurobonduri peste **14–17 mld. EUR/an** în 2029–2031, fiecare 5% depreciere a cursului adaugă `+1.80 pp PIB` la datorie. Recomandăm menținerea emisiunilor `Tezaur / Fidelis` la **38–42 mld. RON/an**, valorificarea integrală a împrumuturilor concesionale PNRR/SAFE (cost ~3.3%–3.7% vs Eurobond ~5.5%–6.4%) și reconstrucția buffer-ului de Trezorerie spre ținta prudențială de **2.0–2.5 luni de GFN**.
5. **Ancorarea legislației pensiilor după 2026 în limitele sustenabilității *r - g*:** Revenirea integrală la formula L360/2023 pe fondul inflației persistente din 2025–2026 ar adăuga aproape `+2.0 pp PIB` la datoria din 2031 (`70.58%` singură, `72.11%` alături de derapaj salarial); indexarea trebuie calibrată progresiv în linie cu convergența spre ținta de **2.8% PIB ESA**.
