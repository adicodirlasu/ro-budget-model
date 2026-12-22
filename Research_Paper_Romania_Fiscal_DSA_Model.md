# Modelarea Integrată a Bugetului General Consolidat, a Finanțării Deficitului și a Sustenabilității Datoriei Publice în România (2024–2031): Cadru Structurat, Calibrare Econometrică și Analiză Stochastică

**Working Paper / Cercetare Aplicată — Finanțe Publice și Econometrie Macro-Fiscală**  
**Platformă:** Antigravity Quantitative Fiscal Engine · **Data:** Decembrie 2026  
**Coduri JEL:** `H68`, `H63`, `E62`, `C53`, `F34`  
**Cuvinte-cheie:** Buget General Consolidat, sustenabilitatea datoriei publice (DSA), puntea Cash–ESA 2010, regula cheltuielilor nete PBSNTM, spread suveran endogen, buclă bănci–suveran, simulări Monte Carlo Cholesky.

---

## Rezumat (Abstract)

Această lucrare propune, calibrează econometric și validează empiric un **model integrat de prognoză bugetară, finanțare a deficitului și analiză a sustenabilității datoriei publice (DSA)** pentru România pe orizontul **2024–2031**. Spre deosebire de proiecțiile bugetare pur contabile care tratează serviciul datoriei, fluxurile europene și creșterea economică drept variabile exogene, arhitectura propusă cuplează **opt module structurale într-un sistem în punct fix** ce rezolvă simultan: (i) dinamica veniturilor și cheltuielilor pe bază **cash** (cu separarea strictă între granturile UE neutre pe deficit și împrumuturile PNRR/SAFE cu impact 1:1); (ii) puntea contabilă **Cash–ESA 2010** și conformitatea cu regula europeană a cheltuielilor primare nete (**PBSNTM / EDP**, Regulamentul UE 2024/1263); (iii) necesarul brut de finanțare (**GFN**) alocat pe **cinci canale** și prețuit prin **ecuații econometrice endogene ale spread-ului suveran** (`ASW 10Y EUR`, `R² = 0.845`; `CDS 5Y`, `R² = 0.882`); (iv) evoluția stocurilor valutare de datorie (`RON/EUR/USD`) cu descompunere exactă **Snowball**; și (v) o **buclă de feedback macro-fiscal** pe multiplicatori keynesieni în economie deschisă.

Validarea *in-sample* (`2024 → 2025`, 1-step-ahead) produce erori de prognoză de **+1.52%** la venituri (`+0.52 pp PIB`), **+0.10%** la cheltuieli (`+0.04 pp PIB`) și **+0.48 pp PIB** la soldul cash, în timp ce proiecția structurală pentru 2026 converge la `-1.00% / -1.13%` față de nowcast-ul sezonier pe primele 10 luni ale anului 2026. Rezultatele pe traiectoria baseline **2024–2031** evidențiază un paradox fiscal major: deși România respectă plafoanele de cheltuieli primare nete PBSNTM, creșterea endogenă a dobânzilor de la **50.5 mld. RON** (2025) la **110.1 mld. RON** (**3.94% PIB**, 2031) și inversarea diferențialului *r - g* (**+1.30 pp** în 2031) mențin deficitul ESA la **-4.22% PIB** și împing datoria publică spre **68.60% PIB** în 2031, cu o probabilitate stochastică Monte Carlo (`N = 500`) de **43.2%** de depășire a pragului de **70% PIB**. Adoptarea unui pachet mixt de consolidare (`S1_PBSNTM_Mixt_28`: digitalizare TVA `-0.7 pp/an` în 2027–2029, `+1 pp` TVA standard, menținerea IMCA și disciplină pe personal/bunuri) atinge exact ținta ESA de **-2.80% PIB** în 2031, înjumătățește riscul datoriei peste 70% PIB (**22.2%**) și inversează panta mediană a datoriei după 2029 (`63.29% PIB` în 2031), la un cost mediu de creștere reală de doar **-0.15 pp/an**.

---

## 1. Introducere și Context Macro-Fiscal

România parcurge în intervalul **2024–2031** una dintre cele mai complexe tranziții fiscal-bugetare din ultimele decenii. După un deficit ESA 2010 de **-9.15% PIB** în 2024 (`-8.64% PIB` cash), pachetele succesive de ajustare din 2025–2026 (OUG 156/2024, Legea 141/2025 și Legea 239/2025 — cota standard de TVA ridicată de la 19% la 21%, impozitul pe dividende crescut la 16%, plafonarea punctului de referință VPR la 81 RON și înghețarea cheltuielilor de personal) reduc semnificativ dezechilibrul primar, proiectând deficitul cash spre **-5.77% PIB** (`-6.11% PIB` ESA) în 2026.

Cu toate acestea, politica fiscală a României pe termen mediu se confruntă simultan cu cinci constrângeri structurale greu de surprins în modelele bugetare liniare: (1) **regula nouă a cheltuielilor primare nete** sub guvernanța europeană reformată (Regulamentul UE 2024/1263 și Planul Bugetar-Structural Național pe Termen Mediu — **PBSNTM**), care exclude cheltuielile cu dobânzile și investițiile finanțate din granturi UE; (2) **divergența contabilă Cash vs. ESA 2010** indusă de dobânzile acumulate (*accrual*), decalajele de livrare a echipamentelor de apărare (**SAFE**) și arieratele; (3) **asimetria fondurilor europene** (granturile PNRR/Coeziune vs. împrumuturile concesionale PNRR și SAFE); (4) **dependența ridicată de piețele de finanțare**, cu un Necesar Brut de Finanțare (**GFN**) de **11.2–12.4% PIB/an**, o datorie în valută de **54%–56%** și un nexus bancar-suveran ridicat (**27.7%** din activele bancare în trimestrul III 2026); și (5) **riscul legislativ al indexării pensiilor** (Legea 360/2023) la reluarea creșterii după înghețarea 2025–2026.

Prezenta cercetare abordează aceste provocări construind un **instrument cantitativ complet, reproductibil și auditat prin teste automate**, care leagă execuția granulară a Bugetului General Consolidat (BGC) de piața titlurilor de stat, dinamica datoriei publice și feedback-ul macroeconomic.

---

## 2. Revizuirea Literaturii de Specialitate (*Review of the Literature*)

Construcția modelului integrează cinci piloni consacrați din literatura macroeconomică și instituțională internațională și românească:

1. **Sustenabilitatea datoriei publice și dinamica diferențialului *r - g*:** Baza formală a analizei sustenabilității derivă din identitatea constrângerii bugetare intertemporale formulată de **Blanchard (1990)** și din testul funcției de reacție fiscală propus de **Bohn (1998)**, conform căruia stabilizarea raportului datorie/PIB necesită un sold primar sensibil pozitiv la acumularea stocului anterior de datorie. **Blanchard (2019)** demonstrează că atunci când rata efectivă a dobânzii rămâne sub creșterea nominală a PIB (*r < g*), costul fiscal al datoriei este redus; însă în economiile emergente cu prime de risc ridicate și creștere potențială în decelerare, inversarea către *r > g* transformă efectul „bulgărelui de zăpadă” (*snowball*) într-un accelerator al datoriei — mecanism confirmat empiric în **European Commission (2024, 2025)** (*Debt Sustainability Monitor*) și în metodologia **IMF (2021, 2022)** (*Sovereign Risk and Debt Sustainability Framework — MAC SRDSF*).
2. **Elasticități fiscale, ajustare ciclică și reforma guvernanței UE:** Estimarea veniturilor fiscale structurale se bazează pe abordarea elasticităților raportate la baze macroeconomice specifice ajustate cu modificările discreționare ale cotelor (metoda *proportional adjustment*, **Girouard și André, 2005**). Pentru ajustarea ciclică și derivarea Soldului Bugetar Ajustat Ciclic (**CAB**), **Mourre et al. (2014, 2019)** stabilesc semi-elasticități oficiale la nivel de stat membru UE (pentru România, `ε_RO = 0.36` pp PIB per 1 pp *output gap*). În plan normativ, **Regulamentul (UE) 2024/1263** înlocuiește prioritatea anterioară pe soldul structural anual cu o traiectorie multianuală a **cheltuielilor primare nete finanțate național**, nete de măsuri discreționare pe venituri (**DRM**) și supuse unui Cont de Control (*control account*) cu praguri stricte de deviație (`0.3% PIB` anual și `0.6% PIB` cumulat).
3. **Spread-uri suverane endogene, datorie externă și Nexus Bănci–Suveran:** Literatura econometrică privind economiile europene și emergente (**Afonso, Arghyrou și Kontonikas, 2015**; **Dell'Erba, Hausmann și Panizza, 2013**) demonstrează că spread-urile suverane răspund neliniar atât la factorii globali de risc (*peer CEE CDS*), cât și la fundamentele interne: nivelul datoriei publice, magnitudinea deficitului și inflația. Totodată, **Acharya, Drechsler și Schnabl (2014)** și **Gennaioli, Martin și Rossi (2014)** formalizează bucla diabolică (*doom-loop*) dintre expunerea suverană a băncilor comerciale și riscul de credit suveran — canal monitorizat activ în România de **BNR (Rapoartele privind Stabilitatea Financiară)**, dat fiind că titlurile de stat deținute de instituțiile de credit (ex-Pilon II) ating **27.70% din active** în T3 2026, amortizate parțial de cererea captivă a fondurilor de pensii Pilon II (**ASF**).
4. **Multiplicatori fiscali și compoziția consolidării fiscale:** Contrar ipotezei expansiunii prin austeritate, **Blanchard și Leigh (2013)** arată că în perioade de *output gap* negativ și consolidare sincronizată, multiplicatorii fiscali subestimați induc erori sistematice în prognozele de creștere. **Ilzetzki, Mendoza și Végh (2013)** evidențiază ierarhia multiplicatorilor în economii deschise cu regim de curs flotant/gestionat: cheltuielile de capital au multiplicatori net superiori (`~0.8–1.0`) cheltuielilor curente (`~0.4–0.6`), în timp ce **Alesina, Favero și Giavazzi (2019)** arată că ajustările bazate preponderent pe cheltuieli produc recesiuni mai blânde decât majorările pure de taxe. Modelul nostru încorporează explicit această ierarhie prin multiplicatori diferențiați (`0.85/0.25` pe investiții/fonduri UE, `0.50/0.15` pe cheltuieli curente și `-0.35/-0.10` pe taxe discreționare).
5. **Simulări stochastice DSA și literatura fiscală din România:** Pentru cuantificarea incertitudinii fiscale în jurul unei traiectorii centrale, **Celasun, Debrun și Ostry (2006)** introduc metoda fan-chart-urilor prin extrageri bootstrap/Cholesky din matricea de covarianță a șocurilor macro-financiare. În contextul românesc, **Consiliul Fiscal** (rapoartele anuale și opiniile privind PBSNTM 2025–2031), **Altar et al. (2010)** (estimarea PIB potențial și filtrul Kalman) și analizele **Dumitru și Stanca** privind sustenabilitatea sistemului public de pensii și colectarea TVA (**VAT Gap ~30%**) furnizează reperele instituționale și parametrice integrate direct în calibrarea modelului de față.

---

## 3. Soluția Propusă și Arhitectura Modulară

Pentru a depăși limitările modelelor parțiale (care nu captează interacțiunea dintre deficit, dobânzi, reevaluare valutară și PIB), am proiectat o **arhitectură cu 8 module deterministe și stochastice**, implementate în Python (`src/models/`) și guvernate de configurații declarative YAML (`config/`).

[[CHART_0_ARCH]]

Fluxul de execuție operează printr-un **solver iterativ în punct fix cu relaxare amortizată** (`run_integrated_model`, parametru de amortizare `ω = 0.65` pentru scenarii deterministe și `ω = 0.85` cu *warm-start* pentru simulările Monte Carlo):
1. **Inițializare și Nucleul BGC (Modulele 1–4):** Din scenariul macro (`macro_baseline.yaml` + șocuri/feedback) și calendarul fondurilor UE (`eu_funds.yaml`), Modulele 2 și 3 proiectează cele **11 fluxuri de venituri** și **12 fluxuri de cheltuieli** cash fără reziduu neexplicat.
2. **Puntea Cash–ESA și Regula PBSNTM (Modulul 7):** Convertește soldul cash `SOLD_t` și dobânzile cash `DOBANZI_t` în agregate ESA 2010 (`ESA_B9_t`, `ESA_D41_t`), calculează `CAB` și monitorizează deviațiile anuale și cumulate față de plafoanele de cheltuieli primare nete (`PBSNTM_aprobat_2025-01` și `EDP_revizuit_2025-07`).
3. **Finanțarea Deficitului și Dobânda Endogenă (Modulul 5):** Calculează Necesarul Brut de Finanțare (`GFN_t`) însumând deficitul cash, rambursările pe stocul existent (snapshot MFP august 2026) și cohorte noi, plus variația buffer-ului Trezoreriei; estimează endogen spread-ul suveran (`ASW 10Y EUR`, `CDS 5Y`) și curba randamentelor; alocă `GFN_t` pe **5 instrumente**; actualizează nexus-ul bancar și Pilonul II; și returnează **dobânda cash endogenă** `DOBANZI_ENDOGENOUS_t`.
4. **Dinamica Datoriei EDP & Snowball (Modulul 6):** Evoluează sub-stocurile valutare (`RON`, `EUR`, `USD`) cu reevaluarea FX explicită și calculează descompunerea exactă Maastricht *Snowball*.
5. **Feedback Macro-Fiscal și Convergență (Modulul 8 / Solver):** Pentru orice șoc sau pachet de consolidare, impulsul fiscal față de traiectoria Baseline ajustează creșterea PIB real, consumul privat, FBCF, inflația și *output gap*-ul. Bucla se repetă până când diferența maximă între iterații pe dobânzi, datorie și PIB scade sub `1e-3` mil. RON (`~20–23` iterații deterministe; `100%` rată de convergență pe cele `2 × 500` simulări Monte Carlo).

---

## 4. Date, Surse și Audit Contabil (`2006–2026`)

Baza empirică a modelului este structurată în `data/processed/` din **54+ fișiere standardizate și auditate automat** (Fazele 1 și 1b), acoperind următoarele domenii:

| Categorie Date | Surse Primare Oficiale | Frecvență / Fereastră | Rol în Model și Verificare |
| :--- | :--- | :--- | :--- |
| **Execuție BGC Cash & Detalii UE** | Ministerul Finanțelor (`bgc_annual_cash.csv`, `bgc_monthly_cash.csv`, `bgc_details_eu_and_extra.csv`) | Lunar (`2006-01..2026-10`), Anual (`2006–2025`) | Reconciliere exactă a celor 11 venituri și 12 cheltuieli (`eroare = 0.000` RON pe 2024–2025 și `2026-01..2026-10`) |
| **Conturi Naționale & EDP** | Eurostat / INS (`edp_annual_deficit_debt.csv`, `cash_esa_bridge_edp.csv`, `ameco_output_gap_cab.csv`, `cofog_annual_s13.csv`) | Anual (`1995–2025`), Trimestrial (`2024–2026-Q2`) | Ancore exacte 2024–2025 `ESA B.9`, `D.41`, `EDP Debt = 1,137.59 mld. RON`, Table 2A/3B bridge și *output gap* |
| **Prognoză Macro & Reguli UE** | CNSP (`cnsp_latest_vintage.csv`, oct. 2026), CE (`net_expenditure_ec_pbsntm.csv`, `pbsntm_edp_ceilings.csv`), `vat_gap_annual.csv` | Anual (`2024–2031`) | Scenariu macro 2024–2029, plafoane nete PBSNTM/EDP, inventar DRM și VAT Gap DG TAXUD (`29.5%–30.0%`) |
| **Piețe Suverane, Serviciul Datoriei & Nexus** | MFP (`debt_service_latest_snapshot.csv` aug. 2026), BNR (`debt_holders_bnr.csv`, `sovereign_bank_nexus_quarterly.csv`), ASF Pilon II, Retail (`Tezaur/Fidelis`), Eurobonduri | Zilnic / Lunar / Trimestrial (`2006–2026-12`) | Runoff exact datorie existentă 2026–2031, curbe RON/EUR/USD, ASW/CDS benchmarks, dețineri bănci (`27.70%`) și Pilon II (`63.64%`) |
| **Demografie, Pensii & Piața Muncii** | INS (`demographics_cohorts_2022_2045.csv`), CNPP (`pensions_cnpp_totals_monthly.csv`), MF posturi bugetare | Lunar / Anual (`2010–2045`) | Dinamica cohortei `65+`, parametrii VPR (`81 RON`), fond brut de salarii și efectul scăderii posturilor publice în 2026 (`-2.1%`) |

---

## 5. Specificația Matematică (16 Ecuații), Calibrare Econometrică și Teste

### 5.1 Sistemul de Ecuații Formale

#### A. Modulul de Venituri Cash (Modulul 2)

[[EQ_BLOCK_REV]]

#### B. Modulul de Cheltuieli Cash și Fonduri UE (Modulele 3 și 4)

[[EQ_BLOCK_EXP]]

[[EQ_BLOCK_EU]]

#### C. Puntea Cash–ESA 2010 și Regula Cheltuielilor Nete PBSNTM (Modulul 7)

[[EQ_BLOCK_ESA_PBSNTM]]

#### D. Finanțarea Deficitului, Spread-ul Endogen, Dobânzile și Dinamica Datoriei *Snowball* (Modulele 5 și 6)

[[EQ_BLOCK_GFN_SPREAD]]

[[EQ_BLOCK_DEBT_SNOWBALL]]

#### E. Bucla de Feedback Macro-Fiscal și Simularea Stochastică Cholesky (Modulul 8)

[[EQ_BLOCK_MACRO_MC]]

---

### 5.2 Estimări Econometrice și Calibrare Parametri (Faza 2)

Tabelul 5.1 prezintă elasticitățile fiscale estimate prin OLS cu erori standard robuste la heteroscedasticitate (`HC1`) pe fereastra anuală `2010–2025` (ajustată pentru modificările discreționare ale cotelor și șocurile pandemice/sectoriale):

| Specificație Econometrică (Fereastră `2010–2025`, `N=16`) | Bază Macro | Elasticitate (`β`) | Eroare Std. (`HC1`) | `t-stat (HC1)` | `p-value` | `R²` | `DW` | Valoare Adoptată în Model |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **TVA (ajustat cotă + d2016/d2020, compoziție)** | `0.75·C + 0.25·FBCF` | **0.974** | 0.304 | 3.21 | 0.0075 | 0.632 | 2.60 | **0.974** |
| **Contribuții sociale (brut)** | Fond brut salarii | **0.885** | 0.115 | 7.71 | 0.0000 | 0.705 | 1.95 | **0.900** *(structural 0.697)* |
| **Impozit pe venit (ajustat cotă 2018/2024–25)** | Fond brut salarii | **0.527** | 0.255 | 2.07 | 0.0609 | 0.540 | 1.32 | **0.950** *(calibrat post-2018)* |
| **Impozit pe profit (contemporan `S1`)** | EBE `NASA_B2A3G_S1` | **1.365** | 0.555 | 2.46 | 0.0287 | 0.472 | 1.44 | **1.250** *(lag `t:1.482, t-1:0.205`)* |
| **Accize (volum real + tarif specific)** | Consum real | **0.244** | 0.272 | 0.90 | 0.3865 | 0.479 | 1.97 | **0.450** *(volum + 100% IPC)* |
| **Venituri nefiscale** | PIB nominal | **1.698** | 0.937 | 1.81 | 0.0913 | 0.278 | 2.40 | **0.400** *(structural + dividende)* |

*Notă: Modelul cu lag distribuit pentru impozitul pe profit (`N=16`, `R²=0.450`) indică o sumă a elasticităților de `1.687` (`β_t = 1.482, p = 0.0137`; `β_{t-1} = 0.205`), din care ponderea normalizată de transmisie este `87.8%` contemporan și `12.2%` cu lag de 1 an. Semi-elasticitatea empirică a soldului EDP la output gap (`2011–2025`, `R²=0.597`) este `0.622`, în timp ce modelul reține reperul instituțional Mourre/CE `0.36`.*

Tabelul 5.2 sintetizează cele două ecuații trimestriale ale spread-ului suveran care guvernează endogen costul finanțării și bucla *doom-loop*:

| Variabilă Explicativă | Ecuația `ASW 10Y EUR` (`2014Q2–2025Q4`, `N=43`) | Ecuația `CDS 5Y USD` (`2012Q1–2025Q4`, `N=56`) |
| :--- | ---: | ---: |
| **Constantă (`α_0`)** | `-95.77` *(HC1 SE = 47.25, p = 0.050)* | `-107.06` *(HC1 SE = 21.77, p < 0.001)* |
| **Peer CEE CDS 5Y (`bps`)** | **`+1.162`** *(t = 5.79, p < 0.001)* | **`+1.231`** *(t = 11.80, p < 0.001)* |
| **Datorie Publică / PIB (`%`)** | **`+2.958`** *(t = 1.85, p = 0.073)* | **`+2.155`** *(t = 3.80, p < 0.001)* |
| **Magnitudine Deficit ESA (`% PIB`)** | **`+11.498`** *(t = 2.49, p = 0.017)* | **`+6.590`** *(t = 4.54, p < 0.001)* |
| **Inflație IPC YoY România (`%`)** | **`+6.550`** *(t = 5.03, p < 0.001)* | — |
| **Calitatea ajustării (`R²` / `RMSE`)** | **`R² = 0.845` · `RMSE = 32.76 bps`** | **`R² = 0.882` · `RMSE = 25.15 bps`** |

Tabelul 5.3 prezintă matricea empirică de corelație `5×5` calibrată pe `61` trimestre (`2011-Q2..2026-Q2`, eroare de reconstrucție Cholesky `1.78 × 10⁻¹⁵`):

| Variabilă (`Δ` Trimestrial) | `σ` Trimestrial | `d_REAL_GDP` | `d_CPI_YOY` | `d_EURRON_PCT` | `d_RO_10Y_RON` | `d_RO_CDS_5Y` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`d_REAL_GDP_YOY` (`pp`)** | 3.416 | **1.000** | -0.174 | +0.144 | -0.061 | -0.151 |
| **`d_CPI_YOY` (`pp`)** | 1.533 | -0.174 | **1.000** | -0.170 | +0.417 | +0.090 |
| **`d_EURRON_PCT` (`%`)** | 0.909 | +0.144 | -0.170 | **1.000** | +0.139 | +0.302 |
| **`d_RO_YIELD_RON_10Y` (`pp`)** | 0.493 | -0.061 | +0.417 | +0.139 | **1.000** | +0.492 |
| **`d_RO_CDS_5Y_BPS` (`bps`)** | 38.018 | -0.151 | +0.090 | +0.302 | +0.492 | **1.000** |

---

### 5.3 Validare Istorică *In-Sample* și Suite Automate de Testare

1. **Testul structural 1-step-ahead (`2024 → 2025`):** Pornind exclusiv din execuția anului 2024, modelul prognozează **2025** cu `VENITURI = 672.75 mld. RON` față de `662.70 mld. RON` realizat (**+1.52%**, `+0.52 pp PIB`, determinat de un decalaj exogen de conformare TVA înaintea majorării cotei din august 2025), `CHELTUIELI = 809.51 mld. RON` față de `808.73 mld. RON` (**+0.10%**, `+0.04 pp PIB`), și `SOLD = -136.77 mld. RON` (`-7.09% PIB`) față de `-146.03 mld. RON` realizat (`-7.57% PIB`, eroare **`+0.48 pp PIB`**). Erorile individuale la impozitul pe profit (`-0.44%`), impozitul pe venit (`+0.45%`), contribuții (`+0.08%`), personal (`+0.00%`) și asistență socială (`+0.31%`) confirmă stabilitatea ecuațiilor structurale.
2. **Validarea 2026 vs. Nowcast Sezonier 10L (`2026-01..2026-10`):** Veniturile structurale 2026 (`725.97 mld.`) diferă cu `-1.00%` de extrapolarea pur sezonieră (`733.31 mld.`), cheltuielile (`846.46 mld.`) cu `-1.14%`, iar dobânzile endogene (`65.65 mld.`) cu doar `-0.28%` față de nowcast (`65.84 mld.`).
3. **Audit contabil și de software (`6/6` suite PASS):** Toate testele automate (`test_phase1_accounting.py`, `test_phase1b_integration.py`, `test_phase2_calibration.py`, `test_phase3_bgc_core.py`, `test_phase4_integrated.py`, `test_phase5_scenarios_and_mc.py`) trec integral (`exit code 0`), verificând identitatea sumelor de venituri/cheltuieli (`< 1e-6`), neutralitatea granturilor UE vs. impactul 1:1 al împrumuturilor PNRR/SAFE, identitatea celor 5 instrumente GFN (`0.0`), descompunerea *Snowball* (`1.55 × 10⁻¹⁴ pp PIB`), reconcilierea lunară 2026–2027 (`1.46 × 10⁻¹¹`), monotonicitatea șocurilor și reproductibilitatea Monte Carlo.

---

## 6. Rezultate Empirice: Baseline, Scenarii, Tornado și Monte Carlo

### 6.1 Traiectoria Baseline Cuplată (`2024–2031`) și Structura Finanțării

| Indicator (`% PIB`, excepție notat) | 2024 (R) | 2025 (R) | 2026 (P) | 2027 (P) | 2028 (P) | 2029 (P) | 2030 (P) | 2031 (P) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **PIB Nominal (mld. RON)** | 1,767.5 | 1,929.9 | 2,086.3 | 2,227.0 | 2,375.0 | 2,517.5 | 2,657.8 | 2,792.3 |
| **Venituri / Cheltuieli Cash (% PIB)** | 32.5 / 41.2 | 34.3 / 41.9 | 34.8 / 40.6 | 33.3 / 38.4 | 32.5 / 37.4 | 32.3 / 36.7 | 31.8 / 35.9 | 31.4 / 35.3 |
| **Sold Cash / Sold ESA B.9 (% PIB)** | **-8.64 / -9.15** | **-7.57 / -7.76** | **-5.77 / -6.11** | **-5.10 / -5.49** | **-4.83 / -5.24** | **-4.46 / -4.84** | **-4.16 / -4.52** | **-3.88 / -4.22** |
| **Sold Structural CAB (% PIB)** | -8.67 | -7.24 | -4.59 | -3.72 | -3.54 | -3.15 | -2.93 | -2.70 |
| **Dobânzi Cash Endogene (mld. RON)** | 36.28 | 50.50 | **65.65** | **73.44** | **83.73** | **92.01** | **101.58** | **110.13** |
| **Creștere Chelt. Nete / Plafon EDP (%)** | 14.3 / 14.3 | 1.32 / 2.8 | -2.51 / 2.6 | 3.34 / 4.6 | 4.12 / 4.4 | 3.50 / 4.2 | 3.08 / 4.0 | 2.91 / 3.8 |
| **GFN Total (mld. RON / *% PIB*)** | — | — | 259.5 (*12.4*) | 249.1 (*11.2*) | 271.2 (*11.4*) | 284.4 (*11.3*) | 297.4 (*11.2*) | 322.1 (*11.5*) |
| **Eurobonduri (mld. EUR) / ASW (bps)** | — | — | 13.2 / 306.5 | 12.5 / 276.5 | 13.7 / 266.5 | 14.4 / 261.1 | 15.4 / 256.6 | 17.2 / 255.2 |
| **Bănci ex-P2 (% active) / P2 (mld. RON)** | — | — | 27.7 / 14.8 | 26.6 / 15.6 | 26.1 / 16.6 | 25.7 / 17.7 | 25.2 / 18.6 | 24.2 / 19.4 |
| **Datorie Brută EDP (% PIB)** | **54.59** | **58.94** | **60.81** | **63.11** | **64.77** | **66.29** | **67.49** | **68.60** |
| **Diferențial *r - g* (pp) / Snowball (pp)** | — | -3.56 / -1.78 | -2.11 / -1.15 | -0.74 / -0.42 | -0.47 / -0.28 | +0.20 / +0.12 | +0.73 / +0.46 | **+1.30 / +0.83** |

[[CHART_4_GFN_MIX]]

### 6.2 Scenarii Deterministe Cuplate (`S0–S7`) și Analiza Tornado

| ID Scenariu | ESA 2027 (% PIB) | ESA 2031 (% PIB) | CAB 2031 (% PIB) | Datorie EDP 2031 (% PIB) | GFN 2031 (% PIB) | Dobânzi 2031 (mld. RON) | Creștere PIB Medie 27–31 (%) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **S0_Baseline** (Politici curente) | -5.49 | -4.22 | -2.70 | 68.60 | 11.54 | 110.13 | 2.14 |
| **S1_PBSNTM_Mixt_28** (Recomandat) | **-4.96** | **-2.80** | **-1.00** | **64.66** | **10.02** | **101.83** | **1.99** |
| **S2_Consolidare_Venituri** (TVA 23% + Profit) | -4.53 | -2.87 | -1.14 | **63.78** | 10.07 | 100.17 | 2.03 |
| **S3_Consolidare_Cheltuieli** (Cheltuieli curente) | -5.25 | -2.89 | -1.06 | 65.68 | 10.14 | 103.77 | 1.97 |
| **S4_Derapaj_L360_Social** (Pensii L360 + salarii) | -5.85 | -5.52 | -4.29 | **72.11** | 12.90 | 118.30 | 2.30 |
| **S5_Stagflatie_Recesiune** (-2pp PIB, +2.5pp IPC) | -5.73 | -4.97 | -2.34 | **71.81** | 12.41 | 129.28 | 1.53 |
| **S6_Downgrade_Junk** (+225bps, +10% FX, Retail) | -5.79 | -5.64 | -3.71 | **75.28** | 12.80 | **148.27** | 1.92 |
| **S7_EU_Absorbtie_Minus_25** (-25% fonduri UE) | -5.54 | -4.39 | -2.58 | **69.90** | 11.86 | 110.54 | 2.25 |

[[CHART_1_SCENARIOS_ESA]]

Matricea Tornado arată că **dinamica PIB real (±1 pp/an)** generează de departe cea mai amplă dispersie asupra datoriei din 2031 (**14.26 pp PIB**, de la `-6.86` la `+7.39 pp`), urmată de **cursul de schimb EUR/RON ±5%** (**3.60 pp**), **regimul de indexare a pensiilor** (**2.74 pp**, `+1.98 pp` la revenirea la L360), **cota standard de TVA ±1 pp** (**2.61 pp**), **spread-ul suveran ±100 bps** (**2.35 pp**), **conformarea TVA** (**2.21 pp**), **absorbția fondurilor UE ±20%** (**1.81 pp**, efect net pervers la tăiere prin feedback macro) și **salariul mediu public ±1 pp/an** (**1.55 pp**).

[[CHART_5_TORNADO]]

### 6.3 Evaluarea Stochastică Monte Carlo (`N = 500`, Cholesky)

| Indicator de Risc / Cuantilă (2031) | S0_Baseline (`N = 500`) | S1_PBSNTM_Mixt_28 (`N = 500`) | Diferență |
| :--- | ---: | ---: | ---: |
| **P(Datorie EDP 2031 > 60% PIB)** | **82.8%** | 65.6% | -17.2 pp |
| **P(Datorie EDP 2031 > 70% PIB)** | **43.2%** | **22.2%** | **-21.0 pp** |
| **P(Datorie EDP 2031 > 75% PIB)** | **23.8%** | **10.6%** | -13.2 pp |
| **P(Deficit ESA 2031 ≤ 3.0% PIB)** | 24.8% | **58.6%** | **+33.8 pp** |
| **P(Deficit ESA 2031 ≤ 2.8% PIB)** | 21.0% | **56.0%** | **+35.0 pp** |
| **P(max GFN 2027–2031 > 15.0% PIB)** | 10.2% | **2.2%** | **-8.0 pp** |
| **Datorie 2031 `[P10 ; Mediana P50 ; P90]` (% PIB)** | `[57.57 ; 68.61 ; 81.41]` | `[52.53 ; 63.29 ; 75.84]` | `-5.32 pp` la P50 |
| **Sold ESA 2031 `[P10 ; Mediana P50 ; P90]` (% PIB)** | `[-6.76 ; -4.22 ; -1.96]` | `[-4.97 ; -2.57 ; -0.39]` | `+1.65 pp` la P50 |

[[CHART_2_MC_DEBT]]

[[CHART_3_MC_ESA_GFN]]

---

## 7. Implicații de Politică Fiscală, Limite și Direcții Viitoare

Rezultatele converg către patru implicații normative clare pentru guvernarea fiscală a României în 2026–2031:
1. **Regula cheltuielilor primare nete nu este suficientă:** Respectarea mecanică a plafoanelor PBSNTM ascunde acumularea serviciului datoriei spre `4% PIB`. Convergența efectivă la `-2.80% PIB` ESA și inversarea pantei datoriei impun o **consolidare primară suplimentară de ~1.4 pp PIB** pe orizontul 2027–2029.
2. **Superioritatea ajustării mixte (`S1`):** O combinație predictibilă de reducere a gap-ului TVA (`-0.7 pp/an`), corecție moderată `+1 pp` TVA standard, păstrare IMCA și disciplină pe personal/bunuri minimizează costul de creștere (`-0.15 pp/an`) și înjumătățește riscul depășirii pragului de `70% PIB` datorie.
3. **Protejarea investițiilor europene și a împrumuturilor concesionale:** Contracția fondurilor UE are efect contraproductiv asupra sustenabilității prin multiplicatorul FBCF (`0.85`). Totodată, utilizarea integrală a împrumuturilor concesionale PNRR/SAFE economisește `~200–250 bps` față de Eurobondurile comerciale.
4. **Administrarea riscului valutar și a lichidității:** Reducerea ponderii datoriei în valută (`54%–56%`), menținerea emisiunilor `Tezaur/Fidelis` (`~40 mld. RON/an`) și reconstrucția buffer-ului Trezoreriei de la `~1.3` luni spre reperul de `2.0–2.5` luni GFN oferă protecție critică împotriva unui șoc de curs (`+3.6 pp` la `+10% EUR/RON`) sau *spread* (`+2.35 pp` per `±100 bps`).

**Limite și direcții viitoare:** Modelul actual utilizează o buclă macro semi-structurală (multiplicatori calibrați) fără o curbă endogenă de reacție monetară Taylor din partea BNR și presupune un vector constant al ponderilor de finanțare reziduală pe piață. Extensiile viitoare vizează cuplarea cu un bloc monetar explicit (ROBOR–curs–IPC) și optimizarea dinamică a maturității portofoliului de titluri de stat în funcție de panta curbei randamentelor.

---

## 8. Referințe Bibliografice

- **Acharya, V., Drechsler, I., & Schnabl, P. (2014).** *A Pyrrhic Victory? Bank Bailouts and Sovereign Credit Risk.* The Journal of Finance, 69(6), 2689–2739.
- **Afonso, A., Arghyrou, M. G., & Kontonikas, A. (2015).** *The Determinants of Sovereign Bond Yield Spreads in the EMU.* ECB Working Paper Series No. 1781.
- **Alesina, A., Favero, C., & Giavazzi, F. (2019).** *Austerity: When It Works and When It Doesn't.* Princeton University Press.
- **Altar, M., Necula, C., & Bobeică, G. (2010).** *Estimating Potential GDP for the Romanian Economy. An Eclectic Approach.* Romanian Journal of Economic Forecasting, 13(3), 5–25.
- **Banca Națională a României (BNR) (2024–2026).** *Rapoarte asupra Stabilității Financiare* și statistici privind deținătorii titlurilor de stat / activele IFM.
- **Blanchard, O. (1990).** *Suggestions for a New Set of Fiscal Indicators.* OECD Economics Department Working Papers No. 79.
- **Blanchard, O. (2019).** *Public Debt and Low Interest Rates.* American Economic Review, 109(4), 1197–1229.
- **Blanchard, O., & Leigh, D. (2013).** *Growth Forecast Errors and Fiscal Multipliers.* American Economic Review, 103(3), 117–120.
- **Bohn, H. (1998).** *The Behavior of U.S. Public Debt and Deficits.* Quarterly Journal of Economics, 113(3), 949–963.
- **Celasun, O., Debrun, X., & Ostry, J. D. (2006).** *Primary Surplus Behavior and Risks to Fiscal Sustainability in Emerging Market Countries: A "Fan-Chart" Approach.* IMF Working Paper WP/06/67.
- **Consiliul Fiscal al României (2024–2026).** *Rapoarte Anuale* și *Opinii privind Planul Bugetar-Structural Național pe Termen Mediu (PBSNTM) și Proiectele de Rectificare Bugetară.*
- **Dell'Erba, S., Hausmann, R., & Panizza, U. (2013).** *Debt Levels, Debt Composition, and Sovereign Spreads in Emerging and Advanced Economies.* Oxford Review of Economic Policy, 29(3), 518–547.
- **European Commission (2024, 2025).** *Debt Sustainability Monitor 2023 / 2024* și *VAT Gap in the EU Reports* (DG TAXUD).
- **European Union (2024).** *Regulation (EU) 2024/1263 on the effective coordination of economic policies and on multilateral budgetary surveillance* & *Council Recommendation on Romania's medium-term fiscal-structural plan (PBSNTM / EDP).*
- **Gennaioli, N., Martin, A., & Rossi, S. (2014).** *Sovereign Default, Domestic Banks, and Financial Institutions.* The Journal of Finance, 69(2), 819–866.
- **Girouard, N., & André, C. (2005).** *Measuring Cyclically-Adjusted Budget Balances for OECD Countries.* OECD Economics Department Working Papers No. 434.
- **Ilzetzki, E., Mendoza, E. G., & Végh, C. A. (2013).** *How Big (Small?) are Fiscal Multipliers?* Journal of Monetary Economics, 60(2), 239–254.
- **International Monetary Fund (2021, 2022).** *Review of the Debt Sustainability Framework for Market Access Countries (MAC SRDSF).* IMF Policy Paper.
- **Mourre, G., Astarita, C., & Princen, S. (2014, 2019).** *Adjusting the Budget Balance for the Business Cycle: The EU Methodology.* European Economy Discussion Paper / Economic Paper 536.
