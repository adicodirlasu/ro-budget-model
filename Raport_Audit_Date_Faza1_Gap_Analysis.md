# Raport de Audit al Datelor (Faza 1) & Gap Analysis: Ce Date Avem Deja și Ce Mai Este Necesar

**Data:** 6 decembrie 2026  
**Status Faza 1:** **Executată și validată** (`tests/test_phase1_accounting.py` — 100% PASS)  
**Surse auditate:** Google Drive (`AI/Data`) + OneDrive (`Codex/Date macro`)

---

## Rezumat Executiv

Auditul folderelor indicate arată că **aproximativ 80% din baza de date necesară modelului de prognoză și finanțare a bugetului României este deja colectată, structurată și actualizată până în toamna/iarna anului 2026**. Pipeline-ul de Faza 1 (`src/etl/ingest_phase1.py`) a ingerat și standardizat aceste surse în **21 de fișiere canonice** în `data/processed/`, verificând automat identitățile contabile BGC (`max |VENITURI - CHELTUIELI - SOLD| ≤ 0,2 mil. RON` pe toate seriile lunare și `≤ 0,1 mil. RON` pe seriile anuale și cumulate).

Ceea ce **lipsește (~20%)** se concentrează pe **4 zone critice**:
1. **Seriile armonizate ESA 2010 & AMECO** (pentru trecerea *Cash → ESA 2010*, *Output Gap* și *Cheltuielile Nete* PBSNTM) — **automatizabile prin API Eurostat/AMECO**;
2. **Bazele macroeconomice de impozitare lipsă din seriile curente** — în special **salariul mediu BRUT** (în prezent există doar cel net), **numărul de salariați** (total și sector public), **Excedentul Brut de Exploatare (EBE)** și **numărul de pensionari / puncte medii**;
3. **Parametrii de politică fiscală istorică și fonduri UE** — seria **VAT Gap** (CE), istoricul măsurilor discreționare ($\Delta\text{Policy}$ / DRM pentru metoda Prest) și calendarul tranșelor **PNRR / Coeziune 2021–2027 / SAFE** post-august 2026;
4. **Completări ale modulului de finanțare** — contribuțiile/deținerile lunare ale **Pilonului II** (ASF), seria istorică a **Buffer-ului valutar al Trezoreriei** (în datele MF extrase există doar note textuale izolate, nu o serie cantitativă continuă) și **construirea curbelor sintetice EUR/USD** din datele zilnice LSEG de Eurobonduri deja aflate în Google Drive (deoarece coloanele `RO_YIELD_EUR_*` și `RO_YIELD_USD_*` din CSV-ul zilnic sunt în prezent goale).

---

## 1. Inventarul Verificat al Datelor Deja Disponibile (Ingerate în Faza 1)

### 1.1. Execuția Bugetară BGC (Google Drive: `AI/Data/Executie bugetara/`)

| Sursă Brută | Fișier Procesat (`data/processed/`) | Acoperire Temporală | Dimensiune / Granularitate | Utilizare în Model |
| :--- | :--- | :---: | :--- | :--- |
| `Executie_bugetara_2006_prezent.xlsx` (sheet `Anual`) | `bgc_annual_cash.csv` | **2006 – 2025** (20 ani) | 17 indicatori canonici BGC (mil. RON) | Calibrare elasticități anuale și validare *in-sample* (2025: Venituri `662.698,2`, Cheltuieli `808.731,4`, Sold `-146.033,2` mil. RON) |
| `Executie_bugetara_2006_prezent.xlsx` (sheet `Lunar`) | `bgc_monthly_cash.csv` | **2006-01 – 2026-10** (250 luni) | Fluxuri lunare diferențiate (mil. RON) | Profile sezoniere X-13, *nowcasting* și profil de lichiditate Trezorerie |
| `Executie_bugetara_2006_prezent.xlsx` (sheet `Cumulat`) | `bgc_cumulat_cash.csv` | **2006-01 – 2026-10** (250 luni) | Cumulat YTD (2026-10: Sold `-81.878,1` mil. RON) | Monitorizare execuție curentă față de ținta anuală |
| `Executie_bugetara_2006_prezent.xlsx` (sheet `Detalii BGC`) | `bgc_details_catalog.csv`, `bgc_details_eu_and_extra.csv` | **2006-01 – 2026-10** (10.776 rânduri) | **209 indicatori distincți**, inclusiv **PNRR grant**, **PNRR împrumut**, **Impozite pe proprietate**, **Alte transferuri** | Completarea liniilor neincluse în cele 17 coloane sintetice (ex. PNRR grant 2026-10: `32.863,8` mil. RON cheltuieli vs. `26.863,7` mil. RON sume primite; PNRR împrumut: `14.332,4` mil. RON) |

### 1.2. Datorie Publică, Finanțare și Piețe Fixed Income (Google Drive: `AI/Data/Datorie publica/`, `Date obligatiuni RON/`, `Date obligatiuni valuta/`, `Fixed Income/`)

| Sursă Brută | Fișier Procesat (`data/processed/`) | Acoperire Temporală | Dimensiune / Granularitate | Utilizare în Model |
| :--- | :--- | :---: | :--- | :--- |
| `Datorie publica/date/proiectii_serviciu_2026_2035.csv` | `debt_service_projections_2026_2035.csv` | **2026 – 2035** (snapshot până la `2026-08-31`) | **1.760 rânduri** (principal & dobânzi pe `creditor_residency` și `issuance_market`) | **Excelent!** Oferă direct profilul oficial al scadențelor (*rollover wall*) și serviciul datoriei *legacy* |
| `Datorie publica/eurostat/datorie_trimestriala_instrumente.csv` | `debt_quarterly_esa.csv` | **2000-Q1 – 2026-Q2** | **6.988 rânduri** (S.13 pe instrumente ESA) | Ancorarea stocului oficial Maastricht / ESA 2010 |
| `Datorie publica/date/subscrieri_tezaur_fidelis.csv` | `financing_retail_tezaur_fidelis.csv` | **2018 – 2026** | **461 tranșe** (231 FIDELIS + 230 TEZAUR), cupoane, maturități, sume subscrise | Calibrarea canalului de finanțare Retail (Modul 5) |
| `Datorie publica/date/euroobligatiuni_emisiuni_redeschideri.csv` | `financing_eurobonds.csv` | **2015 – 2026-11-09** | **65 evenimente** (47 EUR, 18 USD), ISIN, cupon, spread la emisiune, randament | Calibrarea canalului Eurobonduri & cost marginal FX |
| `Datorie publica/bnr/detineri_trimestriale.csv` | `debt_holders_bnr.csv` | **2012-T4 – 2026-T3** | **56 trimestre × 48 coloane** (dețineri bănci, nerezidenți, fonduri, populație) | Calibrarea cererii pe investitori și a *sovereign-bank nexus* |
| `Date obligatiuni RON/ro_ron_benchmarks_daily_lseg.csv` & `Date obligatiuni valuta/ro_eurobonds_daily_lseg_long.csv` | Referință în `phase1_audit_metrics.json` | Până la **2026-12-02** | Randamente zilnice RON (LSEG) + **5.045 rânduri acoperire** Eurobonduri (ZSPREAD, AST_SWPSPD, BMK_SPD) | Estimarea ecuației endogene de spread suveran și a curbelor marginale EUR/USD |
| `Datorie publica/date/rezultate_licitatii.csv` | Referință directă | **2012-01 – 2026-12** (2.675 documente) | Licitații primare MF/BNR (sume anunțate vs. adjudecate, randament mediu/maxim) | Indicator de tensiune la licitațiile interne (*bid-to-cover*) |

### 1.3. Date Macroeconomice, Sector Bancar și Sector Extern (OneDrive `Codex/Date macro/` + Google Drive)

| Sursă Brută | Fișier Procesat (`data/processed/`) | Acoperire Temporală | Dimensiune / Granularitate | Utilizare în Model |
| :--- | :--- | :---: | :--- | :--- |
| `Date_macro_financiare.csv` | `macro_monthly.csv` | **2007-01 – 2026-11** (239 luni) | **25 serii lunare**: HICP, Core, PPI, IPC, salariu **NET**, ROBOR 3M, dobândă BNR/BCE, EUR/RON, Brent, TTF, IPI, Retail, Construcții, Șomaj SA | Baze proxy lunare (*nowcasting*), deflatori/IPC, șomaj și prețuri energie |
| `Date_macro_financiare_zilnic.csv` | `macro_daily_financial.csv` & `macro_monthly_yields_fx.csv` | **2007-01-02 – 2026-11-17** (5.162 zile) | **27 coloane populate** (EUR/RON, ROBOR/ROBID, EURIBOR, BET, SP500, **RO_YIELD_RON 1Y/3Y/5Y/10Y**) | Curba randamentelor RON și variabile financiare pentru matricea Cholesky Monte Carlo |
| `Date_macro_financiare.xlsx` (`Date trimestriale`) | `macro_quarterly_gdp.csv` & `macro_annual_gdp.csv` | **2007-Q1 – 2026-Q2** (78 trim.) / **2007 – 2025** anual | **180 serii PIB** (nominal, real, preț, NSA & SA, pe categorii de utilizări și ramuri CAEN) | Bazele anuale/trimestriale de PIB, consum gospodării, FBCF, import/export, deflator |
| `Sector bancar/Sector_bancar_Romania.xlsx` | `banking_sector_catalog.csv`, `banking_sector_annual.csv`, `banking_sector_monthly.csv` | **2006-01 – 2026-12** (252 luni) | **259 serii catalogate**, inclusiv active totale IFM (`BNR_IFMBL_A` = `1.068.873` mil. RON în 2026-10), depozite AP (`BNR_IFMDL_AP`), credit neguvernamental, stocuri SEC S.122 | Constrângerea de expunere a sistemului bancar (*sovereign-bank nexus*) |
| `Sector extern/Sector_extern_Romania.xlsx` | `external_sector_catalog.csv`, `external_sector_annual.csv` | **2006 – 2026** | **216 serii catalogate** (balanța de plăți, datorie externă, cursuri efective, rezerve BNR) | Corelații macro-externe și vulnerabilități de cont curent |

---

## 2. Gap Analysis: De Ce Alte Date Mai Este Nevoie

Tabelul de mai jos sintetizează toate golurile identificate în auditul Fazei 1, ordonate după impactul critic asupra funcționării celor 8 module:

### 2.1. Prioritate CRITICĂ (Obligatorii pentru Fazele 2–4)

| Ce Lipsește | Modul Afectat | De Ce Este Necesar | Sursă Oficială / Cod Exact | Mod de Obținere |
| :--- | :---: | :--- | :--- | :--- |
| **1. Conturile bugetare anuale ESA 2010 & Notificările EDP** | M2, M3, M6, M7 | Datele existente (`Executie_bugetara`) sunt exclusiv **Cash**. Fără seriile ESA și tabelele EDP nu se poate calibra **Cash → ESA Bridge** și nici verifica ținta UE (<3% PIB). | Eurostat API: **`gov_10a_main`**, **`gov_10dd_edpt1`**, **`gov_10q_ggnfa`**, **`gov_10a_exp`** (COFOG) | **Automatizabil 100%** prin script Python (Eurostat JSON/SDMX API) |
| **2. PIB Potențial & Output Gap oficial** | M1, M7 | Necesare pentru calculul **Soldului Ajustat Ciclic (CAB)** și al componentei ciclice a șomajului în regula **Cheltuielilor Nete**. | Comisia Europeană — baza **AMECO** (`OVGD`, `AVGDGP`, `UBLG`, `UBLGC`) | **Automatizabil** (descărcare CSV/API AMECO) |
| **3. Prognoza oficială CNSP & Plafoanele anuale PBSNTM 2025–2031** | M1, M7, M8 | Ancorele de *Baseline* (2026–2031) pentru PIB, inflație, salarii și traiectoria anuală exactă a **cheltuielilor nete** agreată cu CE. | **CNSP** (`cnp.ro` — Prognoza de toamnă/rectificare) & **MF** (tabelele anuale PBSNTM 2025–2031) | **Manual / Semi-automat** (extragere din PDF/XLS CNSP & MF) |
| **4. Salariu mediu BRUT, Număr salariați & Excedent Brut de Exploatare (EBE)** | M2, M3 | `Date_macro_financiare.csv` conține doar **salariul mediu NET** (`RO_NET_WAGE`). CAS (25%), CASS (10%) și CAM (2,25%) se aplică la **masa salarială BRUTĂ** (număr salariați × salariu brut), iar impozitul pe profit la **EBE** (`B2g_B3g`). | **INS Tempo** (`FOM106`, `FOM104` — inclusiv defalcare sector public vs. privat) & Eurostat **`nasa_10_nf_tr`** (EBE anual/trimestrial) | **Automatizabil** (Eurostat API + INS Tempo JSON API) |
| **5. Număr de pensionari, Punctaj mediu & Proiecții demografice** | M3 | Esențiale pentru ecuația pensiilor sub **Legea nr. 360/2023** ($N^{\text{pens}}_t \cdot \text{VPR}_t \cdot \overline{\text{Puncte}}_t$) și dinamica 2027–2032. | **CNPP / INS Tempo** (`PNS101`, `POP105`) & Eurostat **`proj_23np`** (proiecții populație pe vârste) | **Automatizabil parțial** (`proj_23np` via API Eurostat; CNPP lunar/anual CSV) |

### 2.2. Prioritate RIDICATĂ (Necesare pentru acuratețea econometrică și scenariile de politici)

| Ce Lipsește | Modul Afectat | De Ce Este Necesar | Sursă Oficială / Cod Exact | Mod de Obținere |
| :--- | :---: | :--- | :--- | :--- |
| **6. Seria istorică VAT Compliance Gap & VTTL** | M2 | Pentru a separa efectul ciclului economic de efectul digitalizării (e-Factura/SAF-T) asupra gap-ului de ~30% al României. | **Comisia Europeană (DG TAXUD)** — Rapoartele anuale *VAT Gap in the EU* | **Manual** (tabel anual 2014–2024/2025 din raportul CE) |
| **7. Istoricul impactului măsurilor discreționare ($\Delta\text{Policy}$ / DRM)** | M2, M7 | Necesar atât pentru ajustarea proporțională **Prest** (curățarea modificărilor fiscale din 2015–2026), cât și ca termen $\text{DRM}_t$ în formula **Cheltuielilor Nete**. | **Consiliul Fiscal** (Rapoarte Anuale 2015–2025) & Note de fundamentare **MF** (Legea 141/2025, OUG 89/2025) | **Manual** (tabel structurat în `config/historical_drm.yaml`) |
| **8. Calendarul detaliat al absorbției PNRR, Coeziunii 2021–2027 & SAFE (2026–2030)** | M3, M4 | Din `Detalii BGC` avem execuția istorică PNRR până în 2026-10, dar nu avem profilul prospectiv al tranșelor rămase de grant vs. împrumut și al proiectelor de Coeziune/SAFE pentru a modela *clifful* post-PNRR. | **MIPE** (`monitorpnrr.eu`, rapoarte de progres Coeziune 2021–2027) | **Manual / Semi-automat** |

### 2.3. Prioritate MEDIE (Rafinare Modul Finanțare Deficit & Piețe)

| Ce Lipsește / Necesită Derivație | Modul Afectat | Constatare din Auditul Fazei 1 | Soluție Recomandată |
| :--- | :---: | :--- | :--- |
| **9. Curbele de randament EUR & USD ale României** | M5, M6 | În `macro_daily_financial.csv`, **toate cele 8 coloane `RO_YIELD_EUR_*` și `RO_YIELD_USD_*` sunt 100% goale** (`last=None`), dar datele brute pe ISIN există deja în `Date obligatiuni valuta/ro_eurobonds_daily_lseg_long.csv`! | **Derivare internă (script Faza 1b/2):** interpolare NSS / liniară pe scadențe constante (1Y, 3Y, 5Y, 10Y) din fișierul LSEG existent + adăugare randament Bund 10Y & UST 10Y pentru spread |
| **10. Seria istorică a Buffer-ului Trezoreriei** | M5, M6 | Căutarea automată în `rapoarte_lunare_celule.csv` (6 mențiuni textuale) și `strategii_celule.csv` (0 mențiuni) arată că rezerva valutară a Trezoreriei nu este extrasă ca serie numerică continuă. | Extragere din textele rapoartelor lunare MF / Strategia de administrare a datoriei (număr luni de acoperire GFN sau sold EUR/RON) |
| **11. Fluxuri lunare și portofoliu Pilonul II (Fonduri de Pensii)** | M2, M5 | Necesar pentru a cuantifica cererea structurală internă de titluri de stat generată automat din cota de 4,75% CAS. | Rapoarte trimestriale/lunare **ASF** (active totale, contribuții virate, pondere titluri de stat) |

---

## 3. Rezumatul Execuției Fazei 1 și Pașii Imediați

### Ce s-a livrat în Faza 1:
* **Configurații (`config/`):** [data_sources.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/data_sources.yaml), [tax_parameters.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/tax_parameters.yaml), [bgc_mapping.yaml](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/config/bgc_mapping.yaml).
* **Cod ETL (`src/etl/`):** [xlsx_reader.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/etl/xlsx_reader.py) și [ingest_phase1.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/src/etl/ingest_phase1.py).
* **Date procesate (`data/processed/`):** 21 de fișiere CSV/JSON curate și verificate (inclusiv `bgc_annual_cash.csv`, `bgc_monthly_cash.csv`, `macro_annual_gdp.csv`, `debt_service_projections_2026_2035.csv`, `financing_retail_tezaur_fidelis.csv`, `financing_eurobonds.csv`, `debt_holders_bnr.csv`).
* **Teste automate (`tests/`):** [test_phase1_accounting.py](file:///Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My%20Work/Professional/AI/Budget%20Model/Gemini/tests/test_phase1_accounting.py) — toate cele 3 suite de verificare (existență, identitate contabilă BGC + ancore 2025/2026-10, coerență macro și finanțare) au trecut fără erori.

### Următorii pași propuși pentru închiderea Fazei 1 (Faza 1b) și intrarea în Faza 2:
1. **Script automat `src/etl/fetch_eurostat_ameco.py`:** descărcarea automată via API a seriilor `gov_10a_main`, `gov_10dd_edpt1`, `gov_10q_ggnfa`, `gov_10a_exp`, `nasa_10_nf_tr` (EBE), `proj_23np` și a bazei AMECO (`Output Gap`), plus construirea curbelor sintetice `RO_YIELD_EUR_*` și `RO_YIELD_USD_*` din datele LSEG existente.
2. **Completarea parametrilor manuali:** introducerea în `config/` a tabelului CNSP/PBSNTM 2026–2031, a seriei VAT Gap și a istoricului $\Delta\text{Policy}$ pentru a trece direct la **Faza 2 (Calibrarea elasticităților și a profilurilor sezoniere)**.

---

## 4. Actualizare Faza 1b: Auditul `Date suport buget` & Pregătirea Completă pentru Faza 2

**Data actualizării:** 7 decembrie 2026  
**Status Faza 1b:** **Completată și validată** (`tests/test_phase1_accounting.py` + `tests/test_phase1b_integration.py` — 100% PASS)

În urma descărcării folderului **`AI/Data/Date suport buget`** în Google Drive (plus verificarea subdirectoarelor **`Fixed Income/`**), toate golurile critice identificate inițial au fost acoperite. Baza de date a modelului atinge acum **~97%+ completitudine**, cu **zero blocaje pentru pornirea Fazei 2 (calibrare econometrică)**.

### 4.1. Tabelul Seturilor de Date Noi Ingerate în Faza 1b (`src/etl/ingest_phase1b.py`)

| Categorie / Sursă | Fișier Procesat (`data/processed/`) | Acoperire / Dimensiune | Gol Anterior Închis |
| :--- | :--- | :--- | :--- |
| **Eurostat ESA 2010 Anual** (`gov_10a_main`) | `esa_annual_s13.csv` | **1995 – 2025** (31 ani, 39 col. MIO_NAC & % PIB) | Venituri și cheltuieli S.13 în standard ESA 2010 |
| **Eurostat EDP** (`gov_10dd_edpt1`) | `edp_annual_deficit_debt.csv` | **1995 – 2025** (`2025`: B9 `-7,8%`, GD `58,9%`, PIB `1.929.930` mil. RON) | Deficit/datorie oficială Maastricht & PIB ESA |
| **Eurostat ESA Trimestrial** (`gov_10q_ggnfa`) | `esa_quarterly_s13.csv` | **1995-Q1 – 2026-Q2** (126 trim. × 50 col.) | Serii trimestriale ESA pentru modelare intra-anuală |
| **Eurostat COFOG** (`gov_10a_exp`) | `cofog_annual_s13.csv` | **1995 – 2024** (30 ani, `GF01`–`GF10` + `TOTAL`) | Cheltuieli pe funcții (Apărare, Sănătate, Educație etc.) |
| **Eurostat EBE** (`nasa_10_nf_tr`) | `ebe_annual_national.csv` | **1995 – 2025** (`B2A3G`, `B2G`, `D1` pe `S1`, `S11`, `S12`) | Baza de impozitare pentru Impozitul pe Profit (16%) |
| **AMECO (DG ECFIN)** | `ameco_output_gap_cab.csv` | **1990 – 2028** (`AVGDGP`, `OVGD`, `OVGDP`, `UBLG`, `UBLGAP`, `UBLGAPS`) | PIB potențial, *Output Gap* (`2024`: `-1,34%`, `2025`: `-1,44%`) & CAB |
| **Punte Cash ↔ ESA & Reguli UE** | `cash_esa_bridge_edp.csv`, `net_expenditure_ec_pbsntm.csv`, `pbsntm_edp_ceilings.csv` | EDP `2A–2D` (773 rânduri); Cheltuieli Nete CE (53 rânduri); Plafoane 2025–2031 (44 rânduri) | Reconciliere oficială Cash–ESA & plafoane PBSNTM/EDP |
| **VAT Gap & DRM** | `vat_gap_annual.csv`, `drm_measures_inventory.csv` | VAT Gap **2014 – 2024** (`2023`: `30,0%`, `2024`: `29,5%`); Inventar DRM 2025–2026 | Calibrarea conformării TVA & impactul pachetelor recente |
| **Prognoze CNSP** | `cnsp_baseline_vintages.csv`, `cnsp_latest_vintage.csv` | 5.040 rânduri (`2023–2029`), cel mai recent vintage `2026-10` | Ipotezele oficiale de *Baseline* |
| **Salarii Brute & Posturi Publice** | `labor_gross_payroll_monthly.csv`, `labor_gross_payroll_annual.csv`, `public_sector_posts_monthly.csv` | Salarii brute **2000-01 – 2026-09** (321 luni); Posturi publice **2023-12 – 2026-09** (32 luni) | Masa salarială brută pentru CAS/CASS/CAM și cheltuieli personal |
| **Pensii (CNPP / INS) & Pilon II (ASF)** | `pensions_ins_annual.csv`, `pensions_cnpp_totals_monthly.csv`, `pensions_cnpp_republished.csv`, `pensions_bass_parameters.csv`, `pillar2_asf_monthly.csv`, `pillar2_asf_annual.csv` | Pensionari & pensie medie până în `2026-10`; ASF Pilon II **2008-05 – 2026-10** (222 luni) | Parametrii BASS/pensii și cererea internă a Pilonului II |
| **Demografie EUROPOP2023** (`proj_23np`) | `demographics_cohorts_2022_2045.csv` | **2022 – 2045** (eroare cohorte `0.0`) | Rata de dependență `65+ / 15-64` pentru proiecția pensiilor |
| **Fonduri UE (PNRR/SAFE & Coeziune)** | `eu_funds_pnrr_safe.csv`, `eu_funds_cohesion_annual.csv` | 21 evenimente PNRR/SAFE (`2021–2026`); Coeziune 2021–2027 (`2022–2026`) | Calendarul tranșelor UE și absorbția pe fonduri |
| **Curbe Suverane EUR/USD & Buffer** | `sovereign_curves_daily_full.csv`, `sovereign_curves_monthly_full.csv`, `treasury_buffer_anchors.csv` | **2003-06-25 – 2026-12-04** (`6.105` zile: EUR 10Y `2.917` obs., USD 10Y `3.425` obs., RON 10Y `3.988` obs.) | Curbele complete RON, EUR, USD + 5 ancore publice Buffer |
| **Panel Master Unificat** | `master_annual_panel_2006_2025.csv` | **20 ani (2006–2025) × 64 variabile** | **Inputul principal gata de calibrare pentru Faza 2** |

De asemenea, verificarea folderului `Fixed Income/` a confirmat prezența locală a seriilor zilnice pentru **CDS suveran România 1Y–10Y și țări comparabile** (`cds_sovereign_usd_daily.csv`, 62.361 rânduri) și a curbelor swap **EUR IRS 6M** (159.466 rânduri), **USD OIS SOFR** (35.744 rânduri) și **RON IRS 3M** (26.508 rânduri) — exact ancorele necesare pentru modelarea *asset-swap spread*-ului suveran în Modulul 5.

### 4.2. Ce Nuanțe Minore / Opționale Mai Rămân (Niciuna Blocantă pentru Faza 2)

1. **DRM individual istoric pre-2024 (2015–2023):** Aveți DRM agregat CE pentru 2024–2027 (`ce_cheltuieli_nete_drm_agregat.csv`) și inventarul 2025–2026 (`masuri_fiscale_discretionare.csv`). Pentru ajustarea proporțională **Prest** pe seria 2010–2023 (în special tăierile de cote TVA din 2016–2017 și transferul contribuțiilor din 2018), putem folosi fie **specificația structurală de cotă** (cota efectivă × bază, care nu necesită DRM istoric), fie completăm manual 6–8 valori cheie din rapoartele anterioare ale Consiliului Fiscal în Faza 2.
2. **Bund 10Y / UST 10Y (opțional):** Aveți deja curbele **EUR IRS 6M** și **USD OIS SOFR** în `Fixed Income/curbe_swap/`, suficiente pentru spread-ul *Asset-Swap* al Eurobondurilor. Dacă doriți explicit și spread-ul față de *Germania Bund 10Y / US Treasury 10Y*, acele două serii de randament guvernamental pot fi adăugate opțional.
3. **Buffer Trezorerie & Punctaj mediu CNPP:** Ambele au limitări publice oficiale (nu există serie lunară continuă publicată pentru Buffer, iar punctajul mediu nu e publicat separat lunar de CNPP). Modelul tratează acest lucru nativ: inițializează Buffer-ul pe ultima ancoră observată și îl actualizează endogen din GFN, iar punctajul mediu implicit este derivat din `pensie_medie / VPR`.
4. **Calendarul tranșelor viitoare Coeziune 2027–2030:** Plățile cumulative sunt până în 2026; profilul 2027–2030 va fi parametrizat ca scenariu în `config/eu_funds.yaml` (în Modulul 4).

### 4.3. Concluzie și Trecere la Faza 2
**Nu mai sunt necesare descărcări obligatorii.** Cu `master_annual_panel_2006_2025.csv`, `bgc_monthly_cash.csv`, `sovereign_curves_daily_full.csv` și cele 30 de tabele validate prin `tests/test_phase1b_integration.py`, putem trece direct la **Faza 2: Analiză exploratorie, desezonalizare X-13/profile lunare, calibrarea elasticităților fiscale, a ecuației de spread suveran și a matricei de covarianță Cholesky**.

