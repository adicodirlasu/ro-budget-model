# Model Integrat de Prognoză a Bugetului, Finanțării Deficitului și Sustenabilității Datoriei Publice în România (`RO-BGC / DSA`)

Portal operațional și implementare modulară în Python a cadrului structurat de prognoză a **Bugetului General Consolidat (BGC)**, **punții Cash–ESA 2010**, **regulii europene a cheltuielilor primare nete (PBSNTM / EDP)**, **finanțării deficitului (GFN + spread endogen)** și **analizei stochastice a sustenabilității datoriei publice (DSA)** pentru România pe orizontul **2024–2031**.

- **Website Interactiv (GitHub Pages):** [https://adicodirlasu.github.io/ro-budget-model/](https://adicodirlasu.github.io/ro-budget-model/)
- **Forecast Complet pe Componente & Simulator Guvernamental:** [https://adicodirlasu.github.io/ro-budget-model/forecast_buget.html](https://adicodirlasu.github.io/ro-budget-model/forecast_buget.html)
- **Research Paper (PDF, 11 pag.):** [`docs/downloads/Research_Paper_Romania_Fiscal_DSA_Model.pdf`](docs/downloads/Research_Paper_Romania_Fiscal_DSA_Model.pdf)
- **Prezentare Executivă (PPTX, 14 slide-uri):** [`docs/downloads/Prezentare_Model_Buget_Romania_2024_2031.pptx`](docs/downloads/Prezentare_Model_Buget_Romania_2024_2031.pptx)
- **Raport Final (PDF):** [`docs/downloads/Raport_Final_Model_Buget_Romania_2024_2031.pdf`](docs/downloads/Raport_Final_Model_Buget_Romania_2024_2031.pdf)
- **Buletin Lunar de Actualizare (PDF):** [`docs/downloads/Raport_Actualizare_Lunara_latest.pdf`](docs/downloads/Raport_Actualizare_Lunara_latest.pdf)
- **Date Scenarii (CSV):** [`docs/downloads/phase5_scenarios_summary.csv`](docs/downloads/phase5_scenarios_summary.csv) (+ `phase5_scenarios_paths_2024_2031.csv`, `phase4_integrated_baseline_2024_2031.csv`, `phase5_tornado_matrix.csv`)

## Arhitectură Cuplată în Punct Fix (8 Module)

1. **M1 — Macroeconomie & Demografie:** 4 regimuri macroeconomice cuplate (`CNSP oct. 2026` + modelele surori `RO-GDP` și `RO-INFL` prin `src/etl/sync_sibling_macro_models.py`) + dinamică `INS 65+` (PIB, consum, FBCF, salarii, IPC, EUR/RON, *output gap*).
2. **M2 — Venituri Cash (11 fluxuri):** Elasticități `HC1` (`2010–2025`), conformare TVA (`VAT Gap`), calendar discreționar (`OUG 156/2024`, `L141/2025`, `L239/2025`).
3. **M3 — Cheltuieli Cash (12 fluxuri):** Reguli pe personal, bunuri/servicii, pensii (`capped_pbsntm` vs. `L360/2023`), investiții și dobânzi cuplate endogen.
4. **M4 — Fonduri Europene & SAFE:** Separarea strictă între granturile PNRR/Coeziune (neutre pe deficit) și împrumuturile PNRR/SAFE (impact `1:1`).
5. **M5 — Finanțare GFN & Spread Endogen:** Alocare pe 5 canale (`concesional`, `Tezaur/Fidelis`, `TBills/Titluri RON`, `Eurobonduri EUR/USD`), ecuații econometrice **`ASW 10Y EUR` (`R² = 0.845`)** și **`CDS 5Y` (`R² = 0.882`)**, *doom-loop* bănci–suveran și cerere Pilon II.
6. **M6 — Datorie Publică EDP & Snowball:** Sub-stocuri `RON/EUR/USD`, reevaluare FX explicită și descompunere exactă Maastricht *Snowball*.
7. **M7 — Puntea Cash–ESA 2010 & Regula PBSNTM:** Derivare `ESA B.9`, `D.41`, `CAB`, plafoane `PBSNTM/EDP` și cont de control (`0.3% / 0.6% PIB`).
8. **M8 — Feedback Macro-Fiscal, Scenarii & Monte Carlo:** Multiplicatori diferențiați (`0.85/0.25` capex, `0.50/0.15` curent, `-0.35/-0.10` taxe), **8 scenarii cuplate (`S0–S7`)**, matrice Tornado și **simulări Monte Carlo Cholesky (`5×5`, `N = 500`)**.

## Structura Proiectului

```text
.
├── .github/workflows/pages.yml   # Deploy automat GitHub Pages din ./docs
├── assets/                       # Asset-uri locale vendorizate (plotly.min.js)
├── config/                       # Configurații YAML declarative (surse, reguli, calibrări)
├── docs/                         # Website static bilingv RO/EN (GitHub Pages)
├── outputs/
│   ├── monthly_refresh_latest.md # Cel mai recent buletin lunar Markdown
│   └── monthly_updates/          # Istoric revizuiri (history.json) și rapoarte lunare datate
├── scripts/                      # Generatoare PDF, PPTX, grafice HiDPI și website
├── src/
│   ├── calibration/              # Calibrare econometrică HC1, sezonalitate, spread și Cholesky
│   ├── etl/                      # Ingestie locală (Google Drive/OneDrive) și fetch online (Eurostat/ECB/BNR/MF)
│   ├── models/                   # Cele 8 module fiscale, solver punct fix, scenarii și Monte Carlo
│   └── refresh_monthly.py        # Orchestrator lunar complet
└── tests/                        # 10 suite automate de verificare și audit securitate web
```

> **Notă privind datele proprietare:** Fișierele brute și proprietare (`LSEG/Refinitiv`, surse locale Google Drive `AI/Data` și OneDrive `Codex/Date macro`), cache-ul brut online (`data/raw_online/`) și tabelele intermediare (`data/processed/`) sunt excluse intenționat prin `.gitignore` și nu sunt publicate în repository.

## Comenzi Principale

```bash
# Actualizare lunară hibridă completă (ETL local + online + calibrare + Fazele 3–5 + PDF/PPTX + site + teste)
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -m src.refresh_monthly

# Regenerare website static bilingv în docs/
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 scripts/build_website.py

# Testare website și audit securitate static
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 tests/test_website.py
```

## Citare Recomandată

```bibtex
@techreport{codirlasu2026robgc,
  author      = {Codirlașu, Adrian},
  title       = {Modelarea Integrată a Bugetului General Consolidat, a Finanțării Deficitului și a Sustenabilității Datoriei Publice în România (2024--2031)},
  year        = {2026},
  url         = {https://adicodirlasu.github.io/ro-budget-model/},
  note        = {Coupled Cash--ESA 2010--GFN--DSA Fixed-Point & Cholesky Monte Carlo Pipeline}
}
```
