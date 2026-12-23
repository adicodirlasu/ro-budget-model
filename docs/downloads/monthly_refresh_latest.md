# Buletin Lunar de Actualizare — Model Integrat BGC & DSA România (2026-12)

**Data rulării:** `2026-12-23 23:46`  
**Ultima lună BGC cash detectată:** `2026-10` · **Ultimul trimestru ESA:** `2026-Q2` · **Referință anterioară:** `Fără rulare anterioară (baseline inițial)`

---

## 1. Sumar Executiv și Revizuiri față de Rularea Anterioară

| Indicator Cheie (`2026` / `2031`) | Valoare Curentă | Diferență vs. Anterior | Interpretare |
| :--- | ---: | ---: | :--- |
| **Deficit Cash 2026 (Baseline, % PIB)** | `-5.77%` | — *(referință)* | Ancoră structurală anuală |
| **Deficit ESA B.9 2026 (Baseline, % PIB)** | `-6.11%` | — *(referință)* | Punte Cash–ESA + SAFE/accrual |
| **Datorie EDP 2026 (Baseline, % PIB)** | `60.81%` | — *(referință)* | Stoc curent + FX + buffer |
| **Deficit ESA B.9 2031 (`S0_Baseline`)** | `-4.22%` | — *(referință)* | Politici curente (fără consolidare nouă) |
| **Datorie EDP 2031 (`S0_Baseline`)** | `68.60%` | — *(referință)* | Presiune dobânzi (`110.1 mld.`) |
| **Deficit ESA B.9 2031 (`S1_PBSNTM_Mixt_28`)** | **`-2.80%`** | — *(referință)* | Țintă consolidare mixtă (`-2.80%`) |
| **Datorie EDP 2031 (`S1_PBSNTM_Mixt_28`)** | **`64.66%`** | — *(referință)* | Stabilizare sub `65% PIB` |
| **GFN 2031 (`S0` / `S1`, % PIB)** | `11.54%` / `10.02%` | — *(referință)* | Necesar brut de finanțare |
| **Risc Monte Carlo `P(Datorie > 70% PIB)` (`S0` → `S1`)** | `43.2%` → **`22.2%`** | — *(referință)* | `N = 500` simulări Cholesky |
| **Probabilitate `P(ESA 2031 ≤ -3.0%)` în `S1`** | **`58.6%`** | — *(referință)* | Respectare prag tratat |

---

## 2. Actualizarea Surselor de Date (Hibrid: Local + Live Online)

- **Eurostat API (`gov_10q_ggdebt`, `gov_10q_ggnfa`, `gov_10dd_edpt1`):** Rânduri noi datorie trimestrială = `0`, trimestre noi ESA = `[]`, ani noi EDP = `[]`.
- **BNR XML (`nbrfxrates`):** Status = `ok`, observații noi adăugate = `18`, ultimul curs EUR/RON = `5.3491` (`2026-12-11`).
- **ECB Data Portal (`RO 10Y LTIR`, `EURIBOR 3M`):** Status = `ok`, înregistrări totale = `395`.
- **Ministerul Finanțelor (`mfinante.gov.ro`):** BGC local max = `2026-10` | Execuție MF detectată online = `2026-10` (`0` fișiere/linkuri mai noi) | Datorie MF detectată = ``.

---

## 3. Monitorizare Știri & Indicații de Politică Fiscală (apărute față de ultima rulare)

**Interval monitorizat:** `2026-12-13` → `2026-12-23` · **Știri fiscale relevante:** `14` · **Semnale:** Consolidare `4` | Presiune/Relaxare `2` | Monitorizare `8`  
**Orientare generală:** Tendință de consolidare / disciplină fiscală

**Sinteză indicații legislative & decizii guvernamentale (mapate în simulator):**
- Buget 2027 & OUG nr. 54/2026 („ordonanța trenuleț”): ținta oficială de deficit cash coboară spre 5,3% din PIB în 2027 (de la ~6,2% estimat pentru 2026), cu cheltuieli de dobânzi estimate la 69,5 mld. RON.
- Pensii publice (presiune cheltuieli sociale): VPR crește cu +7,3% de la 81 la 87 RON la 1 ianuarie 2027 (formula Legea 360/2023 vs. ipoteza plafonată 4,6% din baseline PBSNTM); din 2028 pragul neimpozabil/CASS urcă la 3.500 RON. Testabil în simulator prin opțiunea „Integral Legea 360/2023”.
- Salariul minim brut pe economie: majorare programată la 4.600 RON (+6,36% față de 4.325 RON) de la 1 iulie 2027, iar suma neimpozabilă scade de la 200 RON (S1 2027) la 100 RON (S2 2027). Testabil cu sliderul „Salariul minim brut +6%..+7%”.
- Salarii & angajări sector public (consolidare): înghețarea salariilor de bază și sporurilor în 2027 la nivelul dec. 2026 și limitarea angajărilor la stat (echivalent în simulator cu Δ Salarii publice ≈ −4,5 pp în 2027).
- Taxe corporative & locale: eliminarea IMCA din 2027 (deja reflectată în baseline-ul modelului), prelungirea suprataxelor din sectorul bancar și energie/petrol până la finalul lui 2028 și suspendarea indexării automate cu inflația a impozitelor locale în 2027.

| Data | Sursă | Titlu Știre | Canal | Semnal Fiscal | Pârghii Model |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-12-21` | Agerpres | Ministerul Finanțelor a publicat proiectul de buget pe 2027; deficit de 5,3% din PIB și creștere economică de 1,9% | Finanțare, Datorie & Rating | Neutru / Monitorizare | Spread ASW / GFN / Datorie EDP |
| `2026-12-18` | Ziarul Bursa | Ministerul Finanţelor: Moody's evidenţiază reducerea deficitului bugetar al României la o estimare de 6,0% din PIB în 2026 | Finanțare, Datorie & Rating | Consolidare / Pozitiv | Spread ASW / GFN / Datorie EDP |
| `2026-12-22` | romania-actualitati.ro | Sorin Grindeanu: Guvernul reuşeşte să arate românilor că deficitul poate scădea fără tăieri sau îngheţări de pensii şi fără taxe noi | Pensii, Salariu Minim & Social | Consolidare / Pozitiv | Pensii VPR / Legea 360 |
| `2026-12-21` | Mediafax | Ministrul Finanțelor explică structura Legii Bugetului: „E un prim buget post-PNRR”. Cum acoperă Guvernul gaura deficitului în 2027 | Investiții & Fonduri UE | Neutru / Monitorizare | Absorbție Fonduri UE / Capital |
| `2026-12-21` | romania-actualitati.ro | Ministerul Finanţelor intenţionează să prezinte în Guvern proiectul de buget pe anul viitor | Finanțare, Datorie & Rating | Neutru / Monitorizare | Spread ASW / GFN / Datorie EDP |
| `2026-12-20` | tvrinfo.ro | EXCLUSIV. Buşoi: România nu poate reduce TVA la electricitate din cauza deficitului bugetar. Ce măsuri pregătește Guvernul | Taxe & Venituri | Neutru / Monitorizare | TVA / Gap TVA |
| `2026-12-18` | News.ro | Ministerul Finanţelor: Moody’s Ratings evidenţiază progresele României în reducerea deficitului bugetar/ Punctele forte ale economiei şi ale sectorului bancar, contrabalansate de vulnerabilităţile instituţionale, presiunile fiscale şi riscurile politice | Finanțare, Datorie & Rating | Neutru / Monitorizare | Spread ASW / GFN / Datorie EDP |
| `2026-12-21` | Digi24 | Guvernul a aprobat bugetul pe 2027. Deficitul este estimat la 5,3% din PIB, iar cheltuielile depășesc 507... | Finanțare, Datorie & Rating | Consolidare / Pozitiv | Spread ASW / GFN / Datorie EDP |
| `2026-12-21` | Digi24 | Consiliul Fiscal avertizează: Reducerea deficitului la 5,3% din PIB în 2027, o misiune extrem de dificilă | Finanțare, Datorie & Rating | Neutru / Monitorizare | Spread ASW / GFN / Datorie EDP |
| `2026-12-21` | Economedia | Consiliul Fiscal: Deficitul de 5,3% în 2027, foarte greu de atins | Finanțare, Datorie & Rating | Presiune / Relaxare | Spread ASW / GFN / Datorie EDP |
| `2026-12-18` | Agerpres | MF: Moody's evidențiază progresele României în reducerea deficitului bugetar, dar semnalează riscuri privind consolidarea fiscală | Finanțare, Datorie & Rating | Consolidare / Pozitiv | Spread ASW / GFN / Datorie EDP |
| `2026-12-18` | Digi24 | Guvernul a adoptat proiectul. Pensiile cresc cu circa 7,7% din ianuarie 2027. Ce se întâmplă cu pensiile... | Pensii, Salariu Minim & Social | Presiune / Relaxare | Pensii VPR / Legea 360 |

---

## 4. Nowcast Dinamic YTD (`2026-10`)

| Linie Bugetară | Cumulat YTD (mld. RON) | Dinamică YoY (%) | Nowcast Anual Recent (mld. RON) | Nowcast (% PIB) |
| :--- | ---: | ---: | ---: | ---: |
| **VENITURI** | 596.32 | +12.18% | 733.31 | 35.15% |
| **CHELTUIELI** | 678.20 | +5.90% | 856.20 | 41.04% |
| **TVA** | 132.47 | +22.23% | 162.51 | 7.79% |
| **ACCIZE** | 40.43 | +1.95% | 49.71 | 2.38% |
| **CONTRIBUTII** | 183.50 | +6.14% | 222.20 | 10.65% |
| **IMPOZIT_VENIT** | 52.07 | +7.09% | 63.25 | 3.03% |
| **IMPOZIT_PROFIT** | 41.27 | +8.22% | 44.37 | 2.13% |
| **VEN_NEFISCALE** | 43.76 | -5.54% | 49.85 | 2.39% |
| **PERSONAL** | 135.59 | -3.38% | 164.75 | 7.90% |
| **BUNURI_SERVICII** | 87.03 | +9.19% | 109.63 | 5.25% |
| **DOBANZI** | 59.09 | +26.33% | 65.84 | 3.16% |
| **SUBVENTII** | 10.38 | +3.14% | 12.78 | 0.61% |
| **ASISTENTA_SOCIALA** | 208.36 | -0.37% | 249.00 | 11.93% |
| **CAPITAL** | 41.54 | -9.75% | 60.50 | 2.90% |
| **SOLD** | -81.88 | -24.79% | -122.90 | -5.89% |

---

## 5. Traiectoria Baseline Cuplată (`2024–2031`) & Scenarii (`S0–S7`)

| An | Sold Cash (% PIB) | Sold ESA (% PIB) | Dobânzi (mld. RON) | GFN (% PIB) | Datorie EDP (% PIB) | *r - g* (pp) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024 | -8.64% | -9.15% | 36.28 | — | 54.59% | — |
| 2025 | -7.57% | -7.76% | 50.50 | — | 58.94% | -3.56 |
| 2026 | -5.77% | -6.11% | 65.65 | 12.44% | 60.81% | -2.11 |
| 2027 | -5.10% | -5.49% | 73.44 | 11.19% | 63.11% | -0.74 |
| 2028 | -4.83% | -5.24% | 83.73 | 11.42% | 64.77% | -0.47 |
| 2029 | -4.46% | -4.84% | 92.01 | 11.30% | 66.29% | +0.20 |
| 2030 | -4.16% | -4.52% | 101.58 | 11.19% | 67.49% | +0.73 |
| 2031 | -3.88% | -4.22% | 110.13 | 11.54% | 68.60% | +1.30 |

| Scenariu (`2031`) | ESA B.9 2027 | ESA B.9 2031 | Datorie EDP 2031 | GFN 2031 | Dobânzi 2031 (mld.) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **S0_Baseline** | -5.49% | -4.22% | 68.60% | 11.54% | 110.13 |
| **S1_PBSNTM_Mixt_28** | -4.96% | -2.80% | 64.66% | 10.02% | 101.83 |
| **S2_Consolidare_Venituri** | -4.70% | -2.67% | 63.78% | 9.86% | 100.33 |
| **S3_Consolidare_Cheltuieli** | -5.25% | -2.89% | 65.68% | 10.14% | 103.77 |
| **S4_Derapaj_L360_Social** | -5.85% | -5.52% | 72.11% | 12.90% | 118.30 |
| **S5_Stagflatie_Recesiune** | -5.73% | -4.97% | 71.81% | 12.41% | 129.28 |
| **S6_Downgrade_Junk** | -5.79% | -5.64% | 75.28% | 12.80% | 148.27 |
| **S7_EU_Absorbtie_Minus_25** | -5.54% | -4.39% | 69.90% | 11.86% | 110.54 |

---

## 6. Status Verificare Automată & Suite de Teste

| Suită / Verificare | Status | Detalii |
| :--- | :---: | :--- |
| `test_deliverables_paper_and_ppt.py` | **PASS** | rc=0 (0.08s) |
| `test_monthly_refresh.py` | **PASS** | rc=0 (0.38s) |
| `test_phase1_accounting.py` | **PASS** | rc=0 (0.34s) |
| `test_phase1b_integration.py` | **PASS** | rc=0 (0.31s) |
| `test_phase2_calibration.py` | **PASS** | rc=0 (0.33s) |
| `test_phase3_bgc_core.py` | **PASS** | rc=0 (0.44s) |
| `test_phase4_integrated.py` | **PASS** | rc=0 (2.66s) |
| `test_phase5_scenarios_and_mc.py` | **PASS** | rc=0 (6.28s) |
