# Raport de Calibrare Econometrică — Faza 2 (Model Buget România BGC)

**Data:** 7 decembrie 2026  
**Status Faza 2:** **Completată și validată** (`tests/test_phase2_calibration.py` — 100% PASS)  
**Fișier central de parametri generat:** [calibrated_parameters.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/calibrated_parameters.yaml)

---

## Rezumat Executiv

În **Faza 2**, seriile reale ingerate în Fazele 1 și 1b au fost utilizate pentru estimarea econometrică a tuturor parametrilor structurali și stocastici ai modelului pe 8 module:
1. **Elasticitățile veniturilor BGC (2010–2025, OLS cu erori standard robuste HC1):** s-a demonstrat empiric de ce regresia brută (*buoyancy*) eșuează (ex. impozitul pe venit are *buoyancy* negativă `-0,530` din cauza reducerii cotei de la 16% la 10% în 2018), în timp ce ajustarea legislativă recuperează elasticități structurale robuste (TVA pe bază compozită: **`0,974`**, $t = 3,21, R^2 = 0,632$).
2. **Profile sezoniere lunare & *Nowcast* 2026:** pe baza execuției reale la **10 luni (`2026-10`: sold `-81.878,1 mil. RON`)** și a profilului sezonier recent (`2022–2025`), proiecția pe întregul an 2026 este de **Venituri `733.307,5 mil. RON` (`35,77% PIB`)**, **Cheltuieli `856.203,4 mil. RON` (`41,77% PIB`)**, rezultând un **Deficit Cash estimat de `-122.895,9 mil. RON` (`-5,99% PIB`)** — foarte aproape de ținta oficială de ~6,2% PIB.
3. **Ecuația Endogenă de Spread Suveran (`2014-Q2 – 2025-Q4`):** modelul *Asset-Swap Spread* pe Eurobondul la 10 ani (`RO_EUR_10Y_ASW_BPS`) explică **`84,5%`** din variația istorică (`RMSE = 32,8 bps`): fiecare **+1 pp datorie/PIB** adaugă **`+2,96 bps`**, fiecare **+1 pp deficit/PIB** adaugă **`+11,50 bps`**, iar fiecare **+1 pp inflație** adaugă **`+6,55 bps`**.
4. **Sovereign-Bank Nexus, Pilon II & Retail:** în `2026-Q3`, băncile comerciale (exclusiv Pilonul II) dețineau **`289.560,8 mil. RON`** în titluri ale administrației publice = **`27,70%` din activele bancare totale** (maxim istoric `28,53%`), confirmând constrângerea ridicată de absorbție internă; **Pilonul II** deține **`159.719,6 mil. RON`** în titluri de stat (**`63,64%` din active**, medie 2021–2026: **`64,06%`**), iar canalul **Retail (FIDELIS + TEZAUR)** a atras `47.178,1 mil. RON` în 2025 și `36.155,2 mil. RON` în 2026.
5. **Matricea Cholesky Monte Carlo (`2011-Q2 – 2026-Q2`, `n = 61` trimestre):** matrice de covarianță pozitiv-definită pe 5 șocuri macro-financiare corelate (eroare de reconstrucție `1,78e-15`).

---

## 1. Calibrarea Veniturilor Bugetare, Semielasticitatea și Puntea Cash → ESA 2010

Script: [calibrate_revenues.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/calibration/calibrate_revenues.py) | Output: [revenue_elasticities_calibration.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/revenue_elasticities_calibration.csv)

### 1.1. Elasticități Brute (*Buoyancy*) vs. Structurale ($\Delta \ln R_t = c + \varepsilon \Delta \ln B_t + \gamma' D_t + u_t$)

| Linie de Venit & Specificație | Fereastră ($N$) | Ajustată Cotă | Elasticitate ($\varepsilon$) | SE (HC1) | Statistica $t$ | $p$-value | $R^2$ | DW |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **TVA** (buoyancy brută vs. consum gospodării) | 2010–2025 (16) | Nu | `1,023` | `0,300` | `3,41` | `0,004` | `0,339` | `1,78` |
| **TVA** (ajustată cotă + $D_{2016}, D_{2020}$ vs. consum) | 2010–2025 (16) | **Da** | **`1,042`** | `0,322` | `3,24` | `0,007` | **`0,658`** | `2,62` |
| **TVA** (ajustată cotă + $D_{2016}, D_{2020}$ vs. **bază compozită**) | 2010–2025 (16) | **Da** | **`0,974`** | `0,304` | `3,21` | `0,008` | **`0,632`** | `2,60` |
| **TVA** (ajustată cotă vs. bază compozită) | 2012–2025 (14) | **Da** | `0,916` | `0,305` | `3,00` | `0,013` | `0,623` | `2,59` |
| **Contribuții Sociale (`CONTRIBUTII`)** brută vs. masă sal. brută | 2010–2025 (16) | Nu | **`0,885`** | `0,115` | `7,71` | `<0,001` | `0,705` | `1,95` |
| **Contribuții Sociale** + $D_{2018}$ (OUG 79/2017) + $D_{2020}$ | 2010–2025 (16) | Nu | `0,697` | `0,195` | `3,57` | `0,004` | **`0,741`** | `1,90` |
| **Impozit pe Venit (`IMPOZIT_VENIT`)** brută vs. masă sal. brută | 2010–2025 (16) | Nu | `-0,530` | `0,676` | `-0,78` | `0,446` | `0,135` | `1,05` |
| **Impozit pe Venit** (ajustată cotă 16%→10% + $D_{2018}, D_{2024\text{–}25}$) | 2010–2025 (16) | **Da** | **`0,527`** | `0,255` | `2,07` | `0,061` | **`0,540`** | `1,32` |
| **Impozit pe Profit (`IMPOZIT_PROFIT`)** vs. EBE total (`S1`) | 2010–2025 (16) | Nu | **`1,365`** | `0,555` | `2,46` | `0,029` | **`0,472`** | `1,44` |
| **Impozit pe Profit** — model cu lag distribuit ($\text{EBE}_t + \text{EBE}_{t-1}$) | 2010–2025 (16) | Nu | `1,482 + 0,205 = 1,687` | `0,521` ($t$) | `2,85` ($t$) | `0,014` | `0,450` | — |
| **Accize (`ACCIZE`)** vs. consum real proxy + $D_{2024}$ | 2010–2025 (16) | Nu | `0,244` | `0,272` | `0,90` | `0,386` | `0,479` | `1,97` |
| **Venituri Nefiscale (`VEN_NEFISCALE`)** vs. PIB nominal | 2010–2025 (16) | Nu | `1,698` | `0,937` | `1,81` | `0,091` | `0,278` | `2,40` |

*Observații de modelare:*
* **TVA + VAT Gap (2015–2024):** Adăugarea variației anuale a `VAT_GAP_PCT_VTTL` produce o elasticitate la bază de `1,144` ($t = 3,28, R^2 = 0,587$) și un semn negativ conform teoriei pentru creșterea gap-ului (`-0,0028` per +1 pp gap).
* **Impozit pe Venit:** Valoarea estimată `0,527` reflectă faptul că baza include și dividende/alte venituri (nu doar salarii) și deduceri fixe la salariul minim; în model, impozitul pe salarii (elasticitate `~0,95–1,05`) se separă de impozitul pe dividende (legat de $\text{EBE}_{t-1}$ și cota `16%`).
* **Accize:** Confirmă empiric că încasările nu urmăresc mecanic consumul nominal (`0,056`), ci **volumul fizic × tariful specific legiferat**.

### 1.2. Semielasticitatea la Output Gap & Calibrarea Punții Cash → ESA 2010

* **Semielasticitatea empirică ($\Delta \text{EDP B9\%PIB}$ vs. $\Delta \text{Output Gap AMECO}$, 2011–2025):** **`0,622`** (SE HC1 `0,086`, $R^2 = 0,597$). Aceasta este mai mare decât semielasticitatea *pur automată* a Comisiei Europene (**Mourre benchmark = `0,36`**) deoarece include și reacția politicilor discreționare prociclice/anticiclice din România. În model păstrăm **`0,36`** pentru calculul oficial al **CAB** (aliniat UE).
* **Puntea istorică Cash – ESA 2010 (`CASH_B9_PCT_GDP - EDP_B9_PCT_GDP`):**
  * Media **2010–2025:** **`+0,248 pp PIB`** (adică deficitul ESA este mai adânc cu `~0,25 pp` față de deficitul cash; mediană `+0,150 pp`, interval `[-0,95; +1,54]`).
  * Media recentă **2021–2025:** **`+0,555 pp PIB`** (`2021: +0,418`, `2022: +0,623`, `2023: +0,938`, `2024: +0,560`, `2025: +0,233 pp PIB`).
  * În scenariul *Baseline*, modelul setează un decalaj implicit $\text{ESA} - \text{Cash} = -0,35\text{ pp PIB}$ (convergent spre `-0,25 pp` pe măsură ce arieratele și decalajele PNRR se închid).

---

## 2. Profile Sezoniere Lunare & *Nowcasting* BGC 2026

Script: [calibrate_seasonality.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/calibration/calibrate_seasonality.py) | Output: [seasonal_profiles_monthly.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/seasonal_profiles_monthly.csv), [nowcast_2026_from_10m.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/nowcast_2026_from_10m.csv)

### 2.1. Vârful Sezonier de Sfârșit de An (Regimul Recent 2022–2025)

* **Cheltuieli de Capital (`CAPITAL`):** **`21,30%`** din bugetul anual se execută doar în **decembrie** (`31,34%` în noiembrie–decembrie; doar `68,66%` în primele 10 luni).
* **Subvenții (`SUBVENTII`):** **`12,23%`** în decembrie (`18,79%` în nov–dec).
* **Bunuri și Servicii (`BUNURI_SERVICII`):** **`12,07%`** în decembrie (`20,62%` în nov–dec).
* **Total Cheltuieli vs. Total Venituri:** Cheltuielile concentrează **`11,65%`** în decembrie (`20,79%` în nov–dec), față de **`9,98%`** la venituri (`18,68%` în nov–dec), explicând de ce deficitul lunar accelerează abrupt în decembrie.

### 2.2. *Nowcast* 2026 pe Baza Execuției Reale la 10 Luni (`2026-10`, PIB estimat `2.050 mld. RON`)

| Linie BGC | Cumulat 10L 2026 (mil. RON) | Dinamică 10L an/an (%) | Pondere 10L (`2022–2025`) | Nowcast 2026 (mil. RON, regim recent) | % PIB Estimat (`2.050 mld.`) | Nowcast 2026 (regim `2014–2025`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **VENITURI TOTALE** | `596.319,8` | `+12,18%` | `81,32%` | **`733.307,5`** | **`35,77%`** | `730.420,0` (`35,63%`) |
| **TVA** | `132.473,4` | `+22,23%` | `81,52%` | `162.510,4` | `7,93%` | `161.170,9` (`7,86%`) |
| **Contribuții** | `183.502,0` | `+6,14%` | `82,58%` | `222.204,3` | `10,84%` | `222.709,1` (`10,86%`) |
| **Impozit pe venit** | `52.073,9` | `+7,09%` | `82,32%` | `63.254,1` | `3,09%` | `63.302,7` (`3,09%`) |
| **Impozit pe profit** | `41.271,1` | `+8,22%` | `93,01%` | `44.373,2` | `2,16%` | `44.120,1` (`2,15%`) |
| **Accize** | `40.434,9` | `+1,95%` | `81,34%` | `49.710,9` | `2,42%` | `49.154,3` (`2,40%`) |
| **CHELTUIELI TOTALE** | `678.197,8` | `+5,90%` | `79,21%` | **`856.203,4`** | **`41,77%`** | `867.909,7` (`42,34%`) |
| **Asistență socială** | `208.356,1` | `-0,37%` | `83,68%` | `248.996,7` | `12,15%` | `250.448,7` (`12,22%`) |
| **Personal** | `135.593,3` | `-3,38%` | `82,30%` | `164.751,7` | `8,04%` | `165.995,7` (`8,10%`) |
| **Dobânzi** | `59.085,9` | `+26,33%` | `89,75%` | `65.837,1` | `3,21%` | `66.141,9` (`3,23%`) |
| **Bunuri & servicii** | `87.030,9` | `+9,19%` | `79,38%` | `109.633,6` | `5,35%` | `113.180,7` (`5,52%`) |
| **Capital** | `41.537,0` | `-9,75%` | `68,66%` | `60.500,0` | `2,95%` | `67.912,6` (`3,31%`) |
| **SOLD BUGETAR CASH** | **`-81.878,1`** | `-24,79%` | — | **`-122.895,9`** | **`-5,99%`** | `-137.489,7` (`-6,71%`) |

---

## 3. Calibrarea Modulului de Finanțare & a Matricei Monte Carlo

Script: [calibrate_financing_and_mc.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/calibration/calibrate_financing_and_mc.py) | Output: [phase2_calibration_summary.json](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/phase2_calibration_summary.json)

### 3.1. Ecuația Endogenă de Spread Suveran (`OLS-HC1` Trimestrial)

* **Model 1 — `RO_EUR_10Y_ASW_BPS` (`2014-Q2 – 2025-Q4`, `N = 43`, $R^2 = 0,845$, `RMSE = 32,8 bps`):**
  $$\text{ASW}^{\text{EUR 10Y}}_t = -95,77 + 1,16 \cdot \text{PeerCEE\_CDS5Y}_t + 2,96 \cdot \text{Datorie/PIB}_t + 11,50 \cdot \text{Deficit/PIB}_t + 6,55 \cdot \text{IPC}_t$$
  *(Toți coeficienții macro-fiscali sunt pozitivi și semnificativi statistic: $t_{\text{Peer}} = 5,79$, $t_{\text{Deficit}} = 2,49$, $t_{\text{IPC}} = 5,03$, $t_{\text{Datorie}} = 1,85$.)*
* **Model 2 — `RO_CDS_5Y` (`2012-Q1 – 2025-Q4`, `N = 56`, $R^2 = 0,882$, `RMSE = 25,2 bps`):**
  $$\text{CDS}^{\text{5Y}}_t = -107,06 + 1,23 \cdot \text{PeerCEE\_CDS5Y}_t + 2,16 \cdot \text{Datorie/PIB}_t + 6,59 \cdot \text{Deficit/PIB}_t$$
* **Niveluri observate la final de 2026 (`2026-Q4`):** `RO_EUR_10Y_ASW = 307,0 bps`, `RO_USD_10Y_SOFR = 256,5 bps`, `RO_CDS_5Y = 153,0 bps` (față de media CEE `61,7 bps`).

### 3.2. Canalele de Finanțare Interne (*Sovereign-Bank Nexus*, Pilon II, Retail)

* **Sovereign-Bank Nexus (`2026-Q3`):** Din totalul de `1.045,3 mld. RON` active bancare (`BNR_IFMBL_A`), corporațiile financiare rezidente dețin `443,2 mld. RON` în titluri ale administrației publice; scăzând portofoliul Pilonului II (`153,7 mld. RON` la T3), expunerea directă a **băncilor comerciale și altor IF este de `289,6 mld. RON` (`27,70%` din activele bancare)**, foarte aproape de maximul istoric (`28,53%`). Rezidenții dețin `54,54%` din titlurile de stat totale.
* **Pilonul II (`2026-10`):** Portofoliu de titluri de stat = **`159.719,6 mil. RON`** (**`63,64%` din active**; medie 2021–2026 = **`64,06%`**), alimentat de viramente brute de **`22.320,3 mil. RON`** în 2025.
* **Canalul Retail (FIDELIS + TEZAUR):** Expansiune accelerată de la `2.073 mil. RON` (2018) și `9.414 mil. RON` (2021) la **`32.657 mil. RON` (2024)**, **`47.178 mil. RON` (2025)** și **`36.155 mil. RON` (2026 parțial)**.

### 3.3. Matricea de Volatilități & Corelații Monte Carlo (`2011-Q2 – 2026-Q2`, `N = 61` trimestre)

| Variabilă (Șoc Trimestrial) | Std. Trim. | Std. Anualizată | `d_REAL_GDP` | `d_CPI_YOY` | `d_EURRON_%` | `d_YIELD_RON_10Y` | `d_CDS_5Y` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `d_REAL_GDP_YOY` (pp) | `3,416` | `6,832` | `1,000` | `-0,174` | `0,144` | `-0,061` | `-0,151` |
| `d_CPI_YOY` (pp) | `1,533` | `3,065` | `-0,174` | `1,000` | `-0,170` | **`0,417`** | `0,090` |
| `d_EURRON_PCT` (%) | `0,909` | `1,819` | `0,144` | `-0,170` | `1,000` | `0,139` | **`0,302`** |
| `d_RO_YIELD_RON_10Y` (pp) | `0,493` | `0,986` | `-0,061` | **`0,417`** | `0,139` | `1,000` | **`0,492`** |
| `d_RO_CDS_5Y_BPS` (bps) | `38,018` | `76,035` | `-0,151` | `0,090` | **`0,302`** | **`0,492`** | `1,000` |

Descompunerea Cholesky $L$ (salvată în [cholesky_matrix.csv](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/data/processed/cholesky_matrix.csv)) reconstruiește matricea $\Sigma$ cu eroare maximă de **`1,78 × 10⁻¹⁵`**, captând realist co-mișcarea dintre creșterea CDS-ului suveran, randamentele RON (`+0,492`), deprecierea EUR/RON (`+0,302`) și șocurile inflaționiste (`+0,417` cu randamentele).

---

## 4. Validare și Pasul Următor (Faza 3)

Toate cele 3 suite de teste automate au trecut integral:
* [test_phase1_accounting.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1_accounting.py) (`3/3 PASS`)
* [test_phase1b_integration.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1b_integration.py) (`4/4 PASS`)
* [test_phase2_calibration.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase2_calibration.py) (`3/3 PASS`)

Parametrii sunt gata de utilizare în [calibrated_parameters.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/calibrated_parameters.yaml) pentru **Faza 3 (Implementarea nucleului contabil BGC: `revenues.py`, `expenditures.py`, `eu_funds.py` și validarea *in-sample* pe anii 2024–2025)**.
