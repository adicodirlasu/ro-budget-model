# Raport Deep Research: Arhitectura, Datele și Metodologia de Construire a unui Model Modular de Prognoză, Analiză și Finanțare a Bugetului României (BGC)

**Data elaborării:** 6 decembrie 2026  
**Domeniu:** Finanțe Publice, Econometrie Macro-Fiscală, Managementul Datoriei Publice & Modelare de Scenarii  
**Perimetru:** Bugetul de Stat și Bugetul General Consolidat (BGC) al României (metodologie Cash Națională și ESA 2010)

---

## Cuprins
1. [Rezumat Executiv & Contextul Macro-Fiscal al României (2024–2026)](#1-rezumat-executiv--contextul-macro-fiscal-al-rom%C3%A2niei-20242026)
2. [Arhitectura Conceptuală a Modelului (8 Module Interconectate & Frecvență Duală)](#2-arhitectura-conceptual%C4%83-a-modelului-8-module-interconectate--frecven%C8%9B%C4%83-dual%C4%83)
3. [Modelarea Detaliată a Veniturilor Bugetare (pe Componente)](#3-modelarea-detaliat%C4%83-a-veniturilor-bugetare-pe-componente)
4. [Modelarea Detaliată a Cheltuielilor Bugetare (pe Componente)](#4-modelarea-detaliat%C4%83-a-cheltuielilor-bugetare-pe-componente)
5. [Modelarea Finanțării Deficitului, Necesarului Brut de Finanțare (GFN) și Lichidității Trezoreriei](#5-modelarea-finan%C8%9B%C4%83rii-deficitului-necesarului-brut-de-finan%C8%9Bare-gfn-%C8%99i-lichidit%C4%83%C8%9Bii-trezoreriei)
6. [Reconcilierea Cash ↔ ESA 2010, Reguli Fiscale UE, Sustenabilitatea Datoriei (DSA) și Bucla Macro-Fiscală](#6-reconcilierea-cash--esa-2010-reguli-fiscale-ue-sustenabilitatea-datoriei-dsa-%C8%99i-bucla-macro-fiscal%C4%83)
7. [Catalogul Complet al Datelor Necesare și Surselor Oficiale](#7-catalogul-complet-al-datelor-necesare-%C8%99i-surselor-oficiale)
8. [Designul Motorului de Scenarii, Analiză de Sensibilitate și Simulare Stocastică](#8-designul-motorului-de-scenarii-analiz%C4%83-de-sensibilitate-%C8%99i-simulare-stocastic%C4%83)
9. [Pașii Concreți de Construire a Modelului (Roadmap, Arhitectură Tehnică & Validare)](#9-pa%C8%99ii-concre%C8%9Bi-de-construire-a-modelului-roadmap-arhitectur%C4%83-tehnic%C4%83--validare)
10. [Riscuri Metodologice și Capcane Specifice României (Pitfalls)](#10-riscuri-metodologice-%C8%99i-capcane-specifice-rom%C3%A2niei-pitfalls)

---

## 1. Rezumat Executiv & Contextul Macro-Fiscal al României (2024–2026)

Construirea unui model robust de prognoză (*forecast*), analiză structurală și simulare de scenarii pentru finanțele publice ale României presupune modelarea simultană a trei dimensiuni interdependente: **(i) fluxurile de venituri și cheltuieli ale Bugetului General Consolidat (BGC)**, **(ii) mecanismul de finanțare a deficitului și de refinanțare a datoriei ajunse la scadență**, și **(iii) constrângerile instituționale europene (ESA 2010, regula cheltuielilor nete, sustenabilitatea datoriei publice)**.

### 1.1. Perimetrul Instituțional: Bugetul de Stat vs. Bugetul General Consolidat (Legea nr. 500/2002)

O eroare frecventă în analizele ad-hoc este utilizarea termenului „Bugetul de Stat” ca sinonim pentru finanțele publice totale. Conform **Legii nr. 500/2002 privind finanțele publice**, sistemul bugetar unitar al României este agregat în **Bugetul General Consolidat (BGC)**, singurul perimetru relevant pentru deficitul național, datoria publică și raportarea către Eurostat (sectorul S.13 *Administrație Publică* în ESA 2010).

Componentele BGC și mecanismul de consolidare sunt sintetizate în tabelul de mai jos:

| Componentă BGC | Bază Legală Principală | Rol în Sistemul Bugetar | Relația de Consolidare |
| :--- | :--- | :--- | :--- |
| **1. Bugetul de Stat** | Legea nr. 500/2002 | Finanțează autoritățile centrale, ministerele, apărarea, infrastructura mare, dobânzile la datoria guvernamentală; colectează TVA, accize, impozit pe profit și pe venit. | **Furnizor net de transferuri** către BASS, FNUASS, bugete locale și instituții subvenționate. |
| **2. Bugetul Asigurărilor Sociale de Stat (BASS)** | Legea nr. 500/2002 & Legea nr. 360/2023 | Colectează CAS (25%) și plătește pensiile din sistemul public (Pilon I) și alte prestații sociale. | Primește subvenție/transfer de echilibrare de la Bugetul de Stat pentru acoperirea deficitului structural al sistemului de pensii. |
| **3. Fondul Național Unic de Asigurări Sociale de Sănătate (FNUASS)** | Legea nr. 95/2006 & Legea nr. 500/2002 | Colectează CASS (10%) și finanțează serviciile medicale, spitalele și medicamentele compensate. | Primește transferuri de echilibrare de la Bugetul de Stat și contribuții pentru categorii exceptate. |
| **4. Bugetul Asigurărilor pentru Șomaj** | Legea nr. 76/2002 | Colectează cota alocată din CAM (2,25%) și plătește indemnizațiile de șomaj și măsurile active. | Consolidat prin eliminarea transferurilor inter-bugetare. |
| **5. Bugetele Locale (UAT)** | Legea nr. 273/2006 | Bugetele comunelor, orașelor, municipiilor și județelor (impozite locale, servicii publice locale, investiții locale). | Primesc cote defalcate din impozitul pe venit și sume defalcate din TVA + subvenții (ex. PNDL / Anghel Saligny) din Bugetul de Stat. |
| **6. Instituții Publice Autonome & Venituri Proprii** | Legea nr. 500/2002 (art. 1) | Universități, spitale, agenții, instituții finanțate integral/parțial din venituri proprii și subvenții. | Subvențiile de la Bugetul de Stat/Locale se elimină la consolidare. |
| **7. Bugetul Trezoreriei Statului** | Legea nr. 500/2002 & OUG 146/2002 | Gestionează operațiunile de lichiditate, dobânzile și comisioanele aferente contului curent general al Trezoreriei. | Fluxurile interne cu Bugetul de Stat se elimină. |
| **8. Fonduri Externe Nerambursabile (FEN) & Credite Externe** | Legea nr. 500/2002 | Proiecte PNRR (grant + împrumut), Politica de Coeziune 2021–2027, FEADR, credite IFI contractate/garantate de stat. | Granturile UE intră pe venituri și cheltuieli (impact neutru în sold dacă sunt *100% matched*); împrumuturile (ex. PNRR loan) cresc deficitul și datoria. |

**Regula de consolidare contabilă:**
$$\text{Venituri BGC}_t = \sum_{k=1}^{K} V_{k,t} - \sum_{j \neq k} T^{\text{intern}}_{j \to k, t}, \qquad \text{Cheltuieli BGC}_t = \sum_{k=1}^{K} C_{k,t} - \sum_{j \neq k} T^{\text{intern}}_{j \to k, t}$$
Eliminarea transferurilor interne $T^{\text{intern}}_{j \to k, t}$ este obligatorie pentru a evita dubla contabilizare, păstrând însă exactitatea soldului consolidat ($\text{Sold BGC}_t = \text{Venituri BGC}_t - \text{Cheltuieli BGC}_t$).

### 1.2. Ancore Empirice Recente (2024–2026)

Modelul trebuie calibrat pe realitatea fiscală din perioada **2024–2026**, caracterizată prin tranziția de la un deficit bugetar de vârf către o consolidare fiscală severă în cadrul **Procedurii de Deficit Excesiv (EDP)**:

| Indicator Macro-Bugetar | 2024 (Realizat) | 2025 (Realizat) | 2026 (Execuție 9L / Estimări & Ținte) |
| :--- | :---: | :---: | :---: |
| **PIB Nominal (mld. lei)** | ~1.765 | ~1.902 – 1.916 | ~2.037 – 2.086 (CNSP / rectificare) |
| **Creștere reală PIB (%)** | +0,9% (temperată) | ~+0,6% – +0,8% | ~-0,4% (contracție pe fond de consolidare) |
| **Deficit Bugetar Cash (mld. lei / % PIB)** | **152,72 mld. lei** (**8,65% PIB**) | **146,03 mld. lei** (**7,65% PIB**) | 9L: **78,3 mld. lei** (**3,81% PIB**); Țintă an: **~6,2% PIB** (~127,8 mld. lei) |
| **Deficit Bugetar ESA 2010 (% PIB)** | **9,2% – 9,3% PIB** | **7,8% – 7,9% PIB** (~149,7 mld. lei) | Convergență spre ~6,3% – 6,5% PIB |
| **Venituri Totale BGC (mld. lei)** | **574,60** (+10,4% an/an) | **662,70** (+15,3% an/an) | 9L: **522,69** (+11,9% an/an) |
| **Cheltuieli Totale BGC (mld. lei)** | ~727,32 | **808,73** (~42,4% PIB) | Disciplină strictă pe cheltuieli curente (creștere < inflație) |
| **Contribuții de asigurări (mld. lei)** | ~189,5 | **208,03** (+9,8% an/an) | Impact salarii + extindere bază CASS |
| **Impozit pe salarii și venit (mld. lei)** | ~49,1 | **58,82** (+19,9% an/an) | Creștere impozit dividende la 16% (din 1 ian. 2026) |
| **Impozit pe profit (mld. lei)** | — | **~40,9 – 41,0** | IMCA redus la 0,5%; taxă bănci 4% (din iul. 2025) |
| **Asistență socială (mld. lei / % PIB)** | ~224,0 | **250,88** (**13,1% PIB**, +12,0%) | VPR înghețat la 81 lei în 2025–2026 |
| **Cheltuieli de personal (mld. lei / % PIB)** | ~164,6 | **167,72** (**8,8% PIB**, +1,9%) | Plafonări salariale în sectorul public |
| **Dobânzi datorie publică (mld. lei)** | ~36,3 | **50,5 – 50,6** (+39% an/an) | Bugetat 2026: **~60,8 mld. lei** (**~3,0% PIB**) |
| **Investiții publice totale (% PIB)** | — | **~7,2% PIB** (nivel istoric) | Record în T3 2026 (47,81 mld. lei / 2,33% PIB doar în T3) |
| **PNRR executat / renegociat** | — | Grant: ~28,75 mld. lei; Împrumut: ~13,7–14,4 mld. lei | Termen jaloane: **31 aug. 2026**; buget renegociat ~21,1–21,4 mld. EUR (~13,57 mld. grant + ~6,5–7,8 mld. împrumut) |
| **Datorie Publică (% PIB / mld. lei)** | ~54,8% | ~58% – 59% | **Depășire prag 60% PIB**: 60,4% (iul. 2026) → **61,1% PIB** (>1.230 mld. lei în aug. 2026) |
| **Necesar Brut de Finanțare (GFN)** | — | ~250+ mld. lei | **~275 – 285 mld. lei** (planificat **~278,5 mld. lei**: ~127,8 mld. deficit + >150 mld. refinanțări) |

*Surse de ancorare: Ministerul Finanțelor (execuția BGC 2024–2026 și buletinul datoriei publice), Eurostat (notificări EDP), CNSP (prognoze macroeconomice 2025–2028).*

### 1.3. Cadrul de Guvernanță UE: PBSNTM 2025–2031

Modelul de prognoză trebuie să includă nativ regulile **Planului Bugetar-Structural Național pe Termen Mediu (PBSNTM) 2025–2031**, agreat cu Comisia Europeană sub noul cadru de guvernanță economică al UE:
* **Orizont de ajustare:** 7 ani (2025–2031), vizând reducerea deficitului ESA sub pragul de **3% din PIB** (țintă ~2,4%–2,8% până în 2031).
* **Ancora operațională unică:** **Rata de creștere a cheltuielilor primare nete** (plafonată în medie la **~5,2%/an** pe perioada de ajustare), definită ca total cheltuieli publice minus dobânzi, minus cheltuieli matched cu granturi UE, minus cofinanțarea națională aferentă proiectelor UE, minus componenta ciclică a șomajului și minus măsuri *one-off*, ajustate cu impactul măsurilor discreționare pe venituri (DRM).
* **Plafoane structurale țintă (2031):** Cheltuieli de personal reduse de la ~9,3% PIB (2024) spre **~8,3% PIB**; venituri curente crescute spre **~31%–33% PIB** prin reforme fiscale și digitalizare ANAF.

---

## 2. Arhitectura Conceptuală a Modelului (8 Module Interconectate & Frecvență Duală)

Modelul este proiectat ca un sistem modular cu **8 module interconectate** în buclă închisă (endogenă), capabil să ruleze atât prognoze deterministe pe scenarii, cât și simulări stocastice.

### 2.1. Diagrama de Arhitectură și Fluxuri de Date

```mermaid
flowchart TD
    M1["1. Modul Macroeconomic & Demografic (PIB, Consum, Salarii, Inflatie, Curs, Demografie)"]
    M2["2. Modul Venituri Bugetare (TVA, CAS/CASS, Impozit Venit/Profit, Accize, Nefiscale)"]
    M3["3. Modul Cheltuieli Bugetare (Personal, Pensii L360, Bunuri, Subventii, Investitii)"]
    M4["4. Modul Fonduri Europene (PNRR Closeout 2026, Coeziune 2021-2027, SAFE/FEADR)"]
    M5["5. Modul Finantare Deficit & Lichiditate (GFN, Intern/Retail/Eurobonduri/IFI, Buffer, Nexus Bancar)"]
    M6["6. Modul Datorie Publica & DSA (Stoc Valute, Scadente, Dobanzi Endogene, Prag 60% PIB)"]
    M7["7. Modul Bridge Cash-ESA 2010 & Reguli UE (CAB, Cheltuieli Nete PBSNTM, EDP)"]
    M8["8. Motor Scenarii, Sensibilitate & Monte Carlo (6 Scenarii, Tornado, Cholesky Fan Charts)"]

    M1 -->|"Baze impozabile & indexare"| M2
    M1 -->|"Salarii, inflatie, somaj, demografie"| M3
    M4 -->|"Granturi UE (venituri) & cofinantare"| M2
    M4 -->|"Investitii FEN & imprumuturi PNRR/SAFE"| M3
    M2 -->|"Venituri totale BGC"| M5
    M3 -->|"Cheltuieli primare BGC"| M5
    M5 -->|"Mix emisiuni noi & spread marginal"| M6
    M6 -->|"Rambursari principal (rollover wall)"| M5
    M6 -->|"Serviciul datoriei (dobanzi cash/accrual)"| M3
    M2 -->|"Venituri & DRM"| M7
    M3 -->|"Cheltuieli & investitii"| M7
    M6 -->|"Stoc datorie & ajustari dob.|" M7
    M5 -->|"Variatie Buffer (SFA)"| M6
    M7 -.->|"Impuls fiscal & multiplicatori (bucla feedback)"| M1
    M8 -->|"Parametri socuri & politici"| M1
    M8 -->|"Levieri fiscali"| M2
    M8 -->|"Levieri cheltuieli"| M3
    M8 -->|"Parametri piata & rating"| M5
```

### 2.2. Descrierea Succintă a Celor 8 Module

1. **Modulul Macroeconomic & Demografic:** Primește scenariile macro de bază (CNSP/CE/BNR) și integrează bucla endogenă de feedback fiscal (multiplicatori pe investiții, consum public și taxe). Furnizează bazele de impozitare proxy și parametrii de indexare.
2. **Modulul Venituri Bugetare:** Modelează bottom-up fiecare categorie majoră de venituri (metoda elasticităților ajustate + *policy overlays* + evoluția *compliance gap*).
3. **Modulul Cheltuieli Bugetare:** Modelează cheltuielile pe clasificația economică (Titluri MF) cu mapare la clasificația funcțională (COFOG), separând cheltuielile rigide/indexate legal (pensii, personal, dobânzi) de cele discreționare și de capital.
4. **Modulul Fonduri Europene:** Gestionează tranziția critică de la finalizarea **PNRR** (august 2026) către **Politica de Coeziune 2021–2027** și instrumentele dedicate (ex. **SAFE**), separând strict **granturile** (neutre pe soldul bugetar la maturitate, dar cu decalaje cash) de **împrumuturi** (care majorează deficitul și datoria).
5. **Modulul Finanțare Deficit, Necesar Brut de Finanțare (GFN) & Lichiditate Trezorerie:** Calculează anual și lunar necesarul brut de finanțare, alocă emisiunile pe cele 5 canale (bănci interne, retail Fidelis/Tezaur, Eurobonduri, IFI/UE, buffer valutar), impune constrângerile de absorbție internă (*sovereign-bank nexus*) și determină endogen spread-ul suveran marginal.
6. **Modulul Datorie Publică, Serviciul Dobânzilor & DSA:** Urmărește stocul de datorie pe valute (RON, EUR, USD), maturități și instrumente, calculează dobânzile pe stocul *legacy* + emisiunile noi din Modulul 5 și verifică pragurile legale (Legea nr. 69/2010: 45%, 50%, 55%, 60% PIB).
7. **Modulul Bridge Cash ↔ ESA 2010 & Reguli Fiscale UE:** Convertește deficitul cash național în deficit ESA 2010, calculează Soldul Ajustat Ciclic (CAB) pe metodologia Mourre (2019) și verifică respectarea plafonului de **cheltuieli nete** din PBSNTM 2025–2031.
8. **Motorul de Scenarii, Sensibilitate & Monte Carlo:** Orchestrează rulările comparative (6 scenarii predefinite), analizele de tip Tornado și simulările stocastice corelate (1.000–5.000 iterații).

### 2.3. Frecvența Duală a Modelului

Pentru a servi atât nevoile operaționale pe termen scurt (monitorizarea execuției și gestionarea licitațiilor Trezoreriei), cât și planificarea strategică multianuală, modelul operează pe două frecvențe sincronizate:

| Dimensiune | Orizont Lunar / Trimestrial (*Nowcasting & Treasury Cash-Flow*) | Orizont Anual (*Medium-Term Fiscal & DSA*) |
| :--- | :--- | :--- |
| **Orizont de prognoză** | 12–18 luni (anul curent $t$ + primele 6 luni din $t+1$) | 2026–2032 (aliniat cu PBSNTM 2025–2031) |
| **Ancora de date** | Execuția lunară BGC (MF) + calendarul lunar de scadențe & licitații | Conturile Naționale (INS/Eurostat ESA 2010) + execuții anuale BGC |
| **Metodă de proiecție** | Pondere sezonieră istorică + modele ARIMA/MIDAS cu date de frecvență înaltă (consum, salarii lunare, e-Factura) | Ecuații structurale cu elasticități pe termen scurt/lung, legi de indexare și DSA complet |
| **Utilizare critică** | Detecție timpurie a derapajelor lunare, rambursări TVA, sincronizare buffer Trezorerie cu vârfurile de plăți (decembrie) și scadențe | Evaluare traiectorie EDP, conformitate PBSNTM, riscul pragului >60% PIB, sustenabilitate datorie & scenarii macro |

---

## 3. Modelarea Detaliată a Veniturilor Bugetare (pe Componente)

### 3.1. Cadrul Econometric General și Metodologia de Ajustare

În România, seriile istorice de încasări bugetare au suferit modificări legislative frecvente (2016, 2018, 2023, Legea nr. 141/2025, OUG nr. 89/2025). Din acest motiv, estimarea directă a *buoyancy* (receptivitatea brută a veniturilor la PIB) produce coeficienți instabili și inutilizabili în prognoză. Modelul trebuie să distingă strict între:
* **Elasticitatea structurală ($\varepsilon_{i}$):** reacția procentuală a venitului $i$ la o modificare de 1% a bazei sale macroeconomice, **în absența modificărilor legislative**. Seriile istorice se curăță prealabil de modificările discreționare prin **metoda ajustării proporționale (Prest, 1962)**:
  $$R^{\text{adj}}_{i,t} = R_{i,t} \cdot \prod_{s=t_0+1}^{t} \left( \frac{R_{i,s} - \Delta \text{Policy}_{i,s}}{R_{i,s}} \right)$$
* **Buoyancy:** $\frac{\Delta \ln R_{i,t}}{\Delta \ln \text{PIB}_t}$ (include atât baza, cât și pachetele fiscale).

**Ecuația generală de prognoză pe 3 factori (pentru fiecare linie de venit $i$):**
$$R_{i,t} = R_{i,t-1} \cdot \left( 1 + \varepsilon_{i} \cdot \frac{\Delta B_{i,t}}{B_{i,t-1}} \right) + \Delta \text{Policy}_{i,t} + \Delta \text{Compliance}_{i,t}$$

Alternativ, pentru taxele cu modificări frecvente de cotă și gap mare de colectare (în special TVA și accize), se utilizează **specificația structurală de conformare**:
$$R_{i,t} = \tau^{\text{eff}}_{i,t} \cdot B_{i,t} \cdot \left(1 - \text{Gap}_{i,t}\right) + \Delta \text{Timing}_{i,t}$$
unde $\tau^{\text{eff}}_{i,t}$ este cota efectivă ponderată, $B_{i,t}$ este baza macroeconomică nominală, $\text{Gap}_{i,t}$ este deficitul de conformare/evaziune, iar $\Delta \text{Timing}_{i,t}$ captează decalajele de încasare/rambursare.

### 3.2. Specificația Detaliată pe Categorii de Venituri

#### A. Taxa pe Valoarea Adăugată (TVA)
* **Parametri legislativi actuali (2025–2026):** **Legea nr. 141/2025** (în vigoare de la 1 august 2025) a restructurat sistemul la două cote principale: **cota standard de 21%** (majorată de la 19%) și **o singură cotă redusă de 11%** (înlocuind fostele cote de 9% și 5%, aplicată alimentelor de bază — exclus produse cu zahăr adăugat ≥10g/100g și băuturi alcoolice/NC 2202 — medicamentelor, cărților, apei/canalizării, lemnului de foc și HoReCa). Plafonul de scutire pentru întreprinderi mici a urcat la **395.000 lei**, iar plafonul pentru „TVA la încasare” la **5.000.000 lei** (OUG nr. 8/2026). Regimul tranzitoriu de 9% pentru locuințe s-a încheiat treptat în 2026 (Legea nr. 161/2026).
* **Baza macroeconomică compozită ($B^{\text{TVA}}_t$):**
  $$B^{\text{TVA}}_t = w_C \cdot C^{\text{priv}}_t + w_G \cdot G^{\text{bunuri}}_t + w_I \cdot \text{FBCF}^{\text{pub+loc}}_t$$
  (consumul final al gospodăriilor ponderat dominant $w_C \approx 0,72$–$0,75$, plus consumul intermediar al administrației și investițiile supuse TVA-ului nedeductibil/locuințe).
* **Specificitate critică România:** **VAT Compliance Gap ~30% din VTTL** (*VAT Total Tax Liability* — cel mai ridicat din UE). Reducerea acestui gap prin digitalizare (**RO e-Factura**, **SAF-T**, **RO e-Transport**) trebuie modelată explicit prin parametrul $\Delta \text{Gap}_t \in [-2,0\text{ pp}; +0,5\text{ pp}/\text{an}]$, separat de efectul ciclului economic.
* **Distorsiuni cash lunare:** Volumul rambursărilor de TVA către companii este utilizat uneori administrativ ca instrument de management al lichidității între trimestre/sfârșit de an; modelul lunar trebuie să includă un vector de rambursări întârziate (*TVA de rambursat în sold*) care intră direct în reconcilierea **Cash → ESA 2010**.

#### B. Contribuții de Asigurări Sociale (CAS, CASS, CAM) — ~208,03 mld. lei în 2025
* **Cote aplicabile:** **CAS 25%** (pensii), **CASS 10%** (sănătate), **CAM 2,25%** (contribuția asiguratorie pentru muncă plătită de angajator).
* **Baza macroeconomică ($B^{\text{Contrib}}_t$):** Masa salarială brută din economie ($E^{\text{total}}_t \cdot \bar{W}^{\text{brut}}_t$), ajustată cu salariul minim brut (**4.050 lei** în S1 2026 → **4.325 lei** de la 1 iulie 2026; suma neimpozabilă scade de la 300 lei la 200 lei) și veniturile independente/dividende supuse plafoanelor CASS/CAS (6, 12, 24 și plafonul extins la **72 de salarii minime** pentru CASS la activități independente).
* **Ajustarea Pilonului II de pensii:** Din cota de 25% CAS a salariaților eligibili, cota virată către fondurile de pensii administrate privat (**Pilonul II**, 4,75%) reprezintă o **deducere din veniturile BGC** (respectiv o redirecționare din BASS). Totuși, acești bani intră ulterior în piața titlurilor de stat ca cerere structurală internă în Modulul 5 (Finanțare).

#### C. Impozitul pe Salarii și Venit — ~58,82 mld. lei în 2025
* **Componente și cote:** Cota standard **10%** pe salarii și venituri independente; **16%** pe dividende distribuite începând cu **1 ianuarie 2026** (majorată de la 10%); **16%** pe câștigurile din crypto și anumite beneficii ale asociaților (OUG nr. 89/2025); eliminarea facilităților fiscale din IT, construcții și agricultură.
* **Modelare separată a sub-componentelor:**
  1. *Impozit pe salarii:* legat de masa salarială netă de CAS/CASS și de deducerile personale (inclusiv scutirea de 300/200 lei la salariul minim).
  2. *Impozit pe dividende:* sensibil la ciclul profiturilor anterioare ($\text{EBE}_{t-1}$) și la **efectul de *front-loading* fiscal** (distribuiri masive anticipate în 2025 la cota de 10% înainte de majorarea la 16% în 2026, urmate de o contracție temporară a bazei în 2026).

#### D. Impozitul pe Profit, Microîntreprinderi și Taxe pe Cifra de Afaceri — ~41 mld. lei în 2025
* **Regimuri fiscale (2025–2026):**
  * **Impozit pe profit standard:** **16%** aplicat asupra Excedentului Brut de Exploatare ajustat ($\text{EBE}_t$ proxy).
  * **IMCA (Impozit Minim pe Cifra de Afaceri >50 mil. EUR):** redus la **0,5%** în 2026, cu abrogare programată din **2027**.
  * **Taxa suplimentară pe instituțiile de credit (bănci):** majorată de la 2% la **4%** din cifra de afaceri începând cu **1 iulie 2025** (cu excepția băncilor cu cotă de piață <0,2%).
  * **Microîntreprinderi (OUG nr. 89/2025):** plafon **100.000 EUR**, **cotă unică de 1%** în 2026 (cota de 3% a fost eliminată), condiționată de cel puțin un salariat.
* **Lags și plăți anticipate:** Plățile trimestriale și regularizarea anuală (trimestrul I / trimestrul II al anului $t+1$ pentru profitul anului $t$) impun o structură cu lag distributed: $\Delta \ln R^{\text{profit}}_t = \beta_1 \Delta \ln \text{EBE}_t + \beta_2 \Delta \ln \text{EBE}_{t-1}$.

#### E. Accize și Alte Taxe pe Consum
* **Structură:** Produse energetice (carburanți), tutun, alcool, produse cu zahăr adăugat.
* **Specificație hibridă (volum × tarif specific):** Spre deosebire de TVA (care este *ad valorem* și crește automat cu inflația), accizele sunt specifice (lei / unitate fizică). Ecuația corectă este:
  $$R^{\text{Accize}}_{j,t} = \text{Volum}_{j,t}(Y_t, P^{\text{rel}}_{j,t}) \cdot \text{Tarif}_{j,t} \cdot (1 - \text{Gap}^{\text{contrabandă}}_{j,t})$$
  Majorările din Legea nr. 141/2025 trebuie introduse ca șocuri deterministe în $\text{Tarif}_{j,t}$, ținând cont de elasticitatea preț a cererii (negativă, ex. $-0,2$ la $-0,4$ pentru carburanți/tutun) și riscul de migrare spre piața ilicită.

#### F. Impozite pe Proprietate, Venituri Nefiscale și Sume de la UE
* **Impozite și taxe pe proprietate:** Până la operaționalizarea evaluării la valoarea de piață (jalon PNRR), baza are elasticitate foarte redusă față de PIB ($\varepsilon \approx 0,2$–$0,4$), depinzând de indexarea cu inflația de către consiliile locale. **Taxa pe construcții speciale („taxa pe stâlp”)** scade în 2026 și este programată pentru abrogare în **2027**.
* **Venituri nefiscale:** Dividende de la companiile de stat (OUG nr. 64/2001, rată de distribuție 50%–90%), redevențe petroliere/gaze (legate de prețurile TTF/Brent și producție), vânzare certificate CO2 (legate de prețul EUA și volumul licitat), taxe și amenzi. Se modelează **exogen / bottom-up pe mari companii** (Hidroelectrica, Romgaz, Nuclearelectrica, Transgaz, Transelectrica, BNR vărsăminte profit).
* **Sume primite de la UE (Granturi):** Nu au elasticitate față de PIB; sunt determinate integral în **Modulul 4 (Fonduri Europene)** pe baza cererilor de rambursare depuse și aprobate.

### 3.3. Tabel Sintetic al Liniilor de Venituri BGC

| Linie de Venit BGC | Cod ESA 2010 | Bază Macro Proxy ($B_i$) | Elasticitate ($\varepsilon_i$) | Frecvență / Lag | Sensibilitate & Factori Critici |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **TVA (net de rambursări)** | D.211 | Consum privat + Consum intermediar pub. + FBCF impozabilă | $0,95 - 1,05$ | Lunar (lag 1 lună pe declarare) | **VAT Gap ~30%**, cote 21%/11%, rambursări dec. |
| **Contribuții sociale (CAS, CASS, CAM)** | D.61 | Masa salarială brută + venituri indep./dividende | $0,95 - 1,00$ | Lunar (lag 1 lună) | Salariu minim (4.050→4.325 lei), Pilon II (4,75%) |
| **Impozit pe salarii și venit** | D.51A | Masa salarială + dividende distribuite ($t-1$) | $1,05 - 1,20$ | Lunar (salarii) / Anual (decl. unică) | Cotă dividende 16% (2026), *front-loading* 2025 |
| **Impozit pe profit / micro / bănci** | D.51B | EBE nominal ($t$ și $t-1$) + Cifra de afaceri | $1,10 - 1,40$ | Trimestrial + Regularizare T1/T2 | IMCA (abrogat 2027), taxă bănci 4%, micro 1% |
| **Accize** | D.212/D.214 | Consum real (volum fizic carburanți, tutun, alcool) | $0,40 - 0,70$ (volum) | Lunar | Calendar tarifar L141/2025, elasticitate preț, contrabandă |
| **Impozite pe proprietate & locale** | D.29 / D.59 | Stoc imobiliar / indexare IPC | $0,20 - 0,40$ | Semestrial (T1 & T3) | Reforma impozitării la valoarea de piață |
| **Venituri nefiscale** | D.4 / P.11 | Profituri SOE, preț energie/CO2 | Exogen (0,2 – 0,5) | Neregulat (T2 dividende) | Politica de dividende SOE, preț EUA |
| **Granturi UE (FEN / PNRR)** | D.74 / D.92 | Rata de absorbție și jaloane | Exogen (Modul 4) | Neregulat (tranșe) | Închiderea PNRR (aug. 2026), decalaj cash-accrual |

---

## 4. Modelarea Detaliată a Cheltuielilor Bugetare (pe Componente)

Modelarea cheltuielilor trebuie realizată în paralel pe **clasificația economică** (Titlurile din execuția MF: Personal, Bunuri și Servicii, Dobânzi, Subvenții, Asistență Socială, Alte Transferuri, Proiecte FEN/PNRR, Cheltuieli de Capital) și mapată printr-o matrice de trecere la **clasificația funcțională COFOG** (pentru analize sectoriale: Apărare ≥2–2,5% PIB, Sănătate, Educație, Transporturi).

### 4.1. Asistență Socială — 250,88 mld. lei (13,1% PIB în 2025)

Este cea mai mare categorie de cheltuieli și principalul vector de rigiditate bugetară. Se descompune în patru blocuri:

1. **Pensiile din sistemul public (Legea nr. 360/2023):**
   $$\text{Chelt. Pensii}_t = N^{\text{pens}}_t \cdot \text{VPR}_t \cdot \overline{\text{Puncte}}_t \cdot 12 + \text{Ajustări/Ajutoare}_t$$
   unde $N^{\text{pens}}_t$ este numărul mediu de pensionari (modelat demografic pe cohorte de vârstă și speranță de viață), $\overline{\text{Puncte}}_t$ este numărul mediu de puncte (afectat de recalcularea din septembrie 2024 și de noile intrări), iar $\text{VPR}_t$ este Valoarea Punctului de Referință (**81 lei** în 2025–2026).
   * **Regula legală vs. *Policy Switch*:** Conform Legii nr. 360/2023, VPR se indexează anual cu $\pi_{t-1} + 0,5 \cdot g^{\text{real}}_{w,t-1}$ (inflația medie anuală + 50% din creșterea reală a câștigului salarial mediu brut). Însă, în **2025 și 2026**, indexarea a fost suspendată prin OUG/Legea nr. 141/2025 (VPR înghețat la 81 lei). Modelul trebuie să includă un *switch* explicit pentru 2027+: *(a)* aplicare integrală a formulei (~7,3% în 2027), *(b)* indexare plafonată (<5%), *(c)* înghețare combinată cu ajutoare *one-off* pentru pensiile mici.
2. **Pensii de serviciu / speciale & indemnizații:** Modelate distinct pe baze legislative specifice (apărare, interne, magistrați etc.).
3. **Alocații de stat, indemnizații creștere copil și asistență socială:** Funcție de cohortele de copii ($N^{\text{copii}}_t$), rata inflației și decizii discreționare.
4. **Indemnizații de șomaj (componenta anticiclică):**
   $$\text{Șomaj}_t = N^{\text{șomeri indemnizați}}_t(\text{Output Gap}_t) \cdot \text{Indemnizație medie}_t(ISR_t)$$
   Singura componentă de cheltuieli care răspunde automat anticiclic la ciclul economic (intră direct în formula Cheltuielilor Nete UE).

### 4.2. Cheltuieli de Personal — 167,72 mld. lei (8,8% PIB în 2025)

* **Modelare bottom-up pe mari sectoare bugetare ($s \in \{\text{Educație, Sănătate, Apărare/Ordine Publică, Administrație Centrală, Administrație Locală}\}$):**
  $$\text{Personal}_t = \sum_{s} E_{s,t} \cdot \bar{w}^{\text{bază}}_{s,t} \cdot (1 + \alpha^{\text{sporuri}}_{s,t}) \cdot (1 + \tau^{\text{CAM}}) \cdot 12$$
* **Pârghii de scenariu:** Numărul de posturi ocupate $E_{s,t}$ (politică de înghețare a angajărilor / înlocuire parțială 1:2 la pensionări), rata de creștere a salariului de bază $\Delta \bar{w}_{s,t}$, plafonarea sporurilor $\alpha^{\text{sporuri}}_{s,t}$ și calendarul Legii salarizării unitare (jalon PNRR).
* **Constrângere PBSNTM:** Traiectoria agreată cu CE impune scăderea ponderii în PIB a cheltuielilor de personal spre **~8,3% PIB până în 2031**.

### 4.3. Dobânzi (Serviciul Datoriei Publice) — 50,5 mld. lei (2025) → ~60,8 mld. lei (~3% PIB în 2026)

Cheltuielile cu dobânzile **nu trebuie prognozate niciodată ca procent fix din PIB sau prin creștere simplă**. Ele sunt o variabilă **100% endogenă**, furnizată de **Modulele 5 și 6** ca sumă între:
* Cupoanele și dobânzile aferente stocului existent de datorie (*legacy debt*, fixate contractual pe graficul de scadențe sau legate de ratele variabile ROBOR/EURIBOR);
* Dobânzile aferente emisiunilor noi necesare acoperirii $\text{GFN}_t$, evaluate la curba marginală de randament (RON, EUR, USD) în momentul emisiunii.

### 4.4. Bunuri și Servicii

Se împart obligatoriu în două componente cu comportament diferit:
* **Componenta rigidă / indexată la costuri:** Utilități, întreținere, materiale sanitare și medicamente decontate prin FNUASS/spitale (sensibile la inflație, prețuri la energie și volumul de servicii medicale).
* **Componenta discreționară / comprimabilă:** Cheltuieli administrative, consultanță, deplasări, reparații curente — zona în care guvernele operează frecvent tăieri/plafonări în a doua jumătate a anului (așa cum s-a observat în 2025 și 9L 2026, unde creșterea a rămas sub rata inflației).

### 4.5. Subvenții și Alte Transferuri

* **Subvenții:** Transport feroviar/public, energie/termoficare (scheme de compensare-plafonare aflate în retragere), agricultură (subvenții naționale). Se modelează pe programe individuale.
* **Alte transferuri (interne și externe):** Include **contribuția României la bugetul UE** (ancorată la ~1% din Venitul Național Brut — VNB), transferuri către entități publice neincluse sau parțial incluse, despăgubiri ANRP.

### 4.6. Investiții Publice (Cheltuieli de Capital + Proiecte FEN / PNRR) — ~7,2% PIB în 2025

Din perspectivă macro-fiscală și ESA 2010, investițiile trebuie clasificate strict după **sursa de finanțare**, deoarece impactul asupra deficitului și datoriei este radical diferit:

| Categorie Investiții | Exemple Specifice României | Impact Venituri BGC | Impact Deficit (Cash / ESA) | Impact Datorie Publică |
| :--- | :--- | :---: | :---: | :---: |
| **1. Finanțare pur națională (Cheltuieli de capital)** | Programul „Anghel Saligny”, CNI, achiziții echipamente militare naționale | $0$ | **$-100\%$** (crește deficitul 1:1) | **Crește 1:1** |
| **2. Proiecte din Granturi UE (Coeziune 2021–2027, PNRR grant, FEADR)** | Infrastructură rutieră/feroviară, spitale, școli | **$+\text{Grant}$** (la rambursare) | **Neutru** pe termen mediu (cu excepția **cofinanțării naționale** 15–50% și a cheltuielilor neeligibile) | Crește doar pentru cofinanțare + prefinanțare temporară |
| **3. Proiecte din Împrumuturi UE (PNRR Loan, SAFE)** | Autostrăzi/energie PNRR loan, achiziții apărare prin SAFE | $0$ (intră ca sursă de finanțare a deficitului, nu ca venit!) | **$-100\%$** (crește deficitul cash și ESA 1:1 la efectuarea cheltuielii!) | **Crește 1:1** (împrumut avantajos de la CE) |

* **Efectul „Cliff” post-PNRR (după 31 august 2026):** Întrucât termenul-limită de îndeplinire a jaloanelor PNRR este 31 august 2026, modelul trebuie să simuleze în **2027–2028** tranziția investițiilor către **Politica de Coeziune 2021–2027** (regula N+3) și instrumentul **SAFE**, evitând presupunerea nerealistă că ritmul investițional de ~7,2% PIB se menține automat fără un înlocuitor al granturilor PNRR.

---

## 5. Modelarea Finanțării Deficitului, Necesarului Brut de Finanțare (GFN) și Lichidității Trezoreriei

Un model bugetar care se oprește la calculul deficitului este incomplet: în perioade de presiune fiscală și datorie publică >60% PIB, **constrângerea reală a politicii fiscale este capacitatea piețelor financiare de a absorbi emisiunile statului la un cost sustenabil**. Modulul 5 modelează integral mecanica de finanțare a deficitului și legătura acesteia cu Trezoreria Statului.

### 5.1. Ecuația Fundamentală a Necesarului Brut de Finanțare (GFN)

În orice perioadă $t$ (anuală sau lunară), suma totală pe care Ministerul Finanțelor trebuie să o atragă de pe piețe și de la instituțiile financiare este **Necesarul Brut de Finanțare (*Gross Financing Needs* — GFN)**:

$$\text{GFN}_t = \underbrace{\left(C^{\text{prim}}_t + \text{Dob}_t - V_t\right)}_{\text{Deficit Cash}_t} + \text{Scadențe Principal}_t + \Delta \text{Buffer Trezorerie}_t + \text{Alte Operațiuni Financiare Nete}_t$$

unde:
* $\text{Deficit Cash}_t$ reprezintă finanțarea netă a bugetului general consolidat (inclusiv eventualele împrumuturi/garantări executate);
* $\text{Scadențe Principal}_t$ reprezintă volumul titlurilor de stat (interne și eurobonduri) și al împrumuturilor care ajung la maturitate în perioada $t$ (*rollover wall*);
* $\Delta \text{Buffer Trezorerie}_t = \text{Buffer}_t - \text{Buffer}_{t-1}$ (creșterea rezervei valutare a Trezoreriei majorează necesarul de emisiune; utilizarea/reducerea buffer-ului reduce necesarul de apel la piață).

**Ancorare empirică 2026:** Necesarul brut de finanțare estimat pentru 2026 este de **~278,5 miliarde lei** (**~13,5% din PIB**), compus dintr-un deficit bugetar țintă de ~6,2% PIB (**~127,8 miliarde lei**) și refinanțări ale datoriei ajunse la scadență de **>150 miliarde lei**. Aceasta plasează România aproape de pragul critic de vigilență al FMI pentru piețele emergente (10%–15% din PIB/an).

### 5.2. Cele 5 Canale de Finanțare și Modelarea Constrângerilor de Absorbție

Modelul alocă $\text{GFN}_t$ între cele 5 canale reale utilizate de Ministerul Finanțelor:

| Canal de Finanțare | Instrumente Principale | Monedă | Cost Marginal & Determinanți | Capacitate de Absorbție / Constrângere Cheie |
| :--- | :--- | :---: | :--- | :--- |
| **1. Piața Internă Instituțională (BNR / SaFIR)** | Certificate de trezorerie (<1 an), Obligațiuni *benchmark* (2–15 ani) | RON, EUR intern | Randamente curba RON (~6,0%–6,7% pe 10Y în 2025–2026), dependente de dobânda BNR, inflație și excesul de lichiditate interbancară | **Sovereign-Bank Nexus** (băncile dețin ~21%–27% din active în creanțe pe stat — cel mai mare nivel din UE) + cererea recurentă a **Pilonului II** |
| **2. Piața Internă de Retail (Populație)** | **FIDELIS** (listat BVB, tranșe donatori) & **TEZAUR** (Trezorerie, Poștă, Ghișeul.ro, SPV) | RON, EUR | Dobândă neimpozabilă; spread pozitiv față de depozitele bancare nete de impozit (10%) | Rata de economisire a gospodăriilor și competiția cu depozitele bancare; capacitate estimată ~35–50 mld. lei/an |
| **3. Piețele Externe (Eurobonduri — Program EMTN)** | Eurobonduri senior unsecured, *Green Bonds*, plasamente private | EUR, USD (și JPY) | $i^{\text{EUR}}_t = y^{\text{Bund}}_t + \text{Spread}^{\text{RO}}_t$; expunere directă la riscul de curs EUR/RON și USD/RON | Sensibilă la apetitul global de risc, ratingul suveran (*investment grade* vs. *junk*) și lichiditatea globală |
| **4. Împrumuturi Instituționale & UE (IFI / Concesionale)** | Împrumuturi **PNRR**, instrumentul **SAFE**, linii **BEI, BERD, Banca Mondială, BDCE** | EUR | Sub nivelul pieței (costul de finanțare al CE/IFI + marjă minimă) | Condiționată de îndeplinirea jaloanelor (PNRR), eligibilitatea proiectelor (SAFE/BEI) și capacitatea de implementare |
| **5. Buffer-ul (Rezerva Valutară) al Trezoreriei** | Depozite valutare ale MF la BNR | EUR / USD | Cost de oportunitate (*negative carry* = dobânda plătită la emisiune minus randamentul depozitului) | Țintă prudențială: acoperirea a **~4 luni de GFN**. Utilizarea (ex. -2 mld. EUR) este temporară și necesită refacere |

#### Ecuațiile cheie ale canalelor de finanțare în model:

1. **Constrângerea de absorbție pe piața bancară internă (*Sovereign-Bank Nexus*):**
   $$\Delta \text{Titluri}^{\text{bănci}}_t \le \bar{\theta}_{\text{bank}} \cdot \text{Active Bancare}_t - \text{Stoc}^{\text{bănci}}_{t-1}$$
   unde $\bar{\theta}_{\text{bank}}$ reprezintă plafonul prudențial de concentrare (ex. 25%–28% din activele bancare totale). Dacă emisiunile interne necesare depășesc suma dintre capacitatea rămasă a băncilor, intrările nete ale fondurilor de pensii **Pilonul II** (legate direct de fluxul de CAS din Modulul 3: $D^{\text{P2}}_t \approx \phi_{\text{titluri}} \cdot \text{Viramente P2}_t$, cu $\phi_{\text{titluri}} \approx 0,60$–$0,65$) și cererea nerezidenților pe piața locală, modelul generează automat un **efect de *spillover***: fie randamentul intern trebuie să crească (pentru a atrage nerezidenți și retail), fie excesul de GFN este împins pe piețele externe (Eurobonduri).

2. **Cererea pe canalul Retail (FIDELIS & TEZAUR):**
   $$F^{\text{retail}}_t = F^{\text{retail}}_{t-1} \cdot \left(1 + g^{\text{venituri}}_t\right) + \gamma_r \cdot \left(r^{\text{Fidelis/Tezaur}}_t - r^{\text{depozite net}}_t\right)$$
   Captează sensibilitatea populației la avantajul fiscal al neimpozitării dobânzilor la titlurile de stat față de impozitul de 10% pe dobânzile bancare.

3. **Ecuația endogenă a Spread-ului Suveran pe Eurobonduri:**
   $$\text{Spread}^{\text{RO}}_t = \alpha_0 + \alpha_1 \cdot \text{Deficit}^{\text{ESA}}_t + \alpha_2 \cdot \max\left(0,\, d_{t-1} - 60\%\right) + \alpha_3 \cdot \text{GFN}^{\% \text{PIB}}_t + \alpha_4 \cdot \text{VIX/GlobalRisk}_t + \Delta \text{Rating}_t$$
   Această ecuație asigură **nelinearitatea critică** în scenarii de stres: depășirea pragului de 60% din PIB (survenită în 2026) și un eventual *downgrade* la categoria nerecomandată investițiilor (*junk*) determină un salt discontinuu al $\Delta \text{Rating}_t$ (ex. $+100$ până la $+200$ bps).

### 5.3. Structura de Maturități, Mixul de Finanțare și Indicatorii de Risc

Strategia de administrare a datoriei publice a Ministerului Finanțelor operează prin echilibrarea riscului de refinanțare cu riscul valutar și costul finanțării. Modelul trebuie să urmărească dinamic următorii **6 indicatori de risc**:

1. **Mixul de finanțare intern / extern:** În 2026, structura planificată a înclinat puternic spre surse interne/locale combinat cu emisiuni externe și linii IFI/UE (în funcție de condițiile de piață, MF ajustează ponderea intern vs. extern — de ex., în unele exerciții ~65–75% intern vs. 25–35% extern, sau invers atunci când piața internă este saturată și se recurge la Eurobonduri/PNRR/SAFE). Modelul permite configurarea ponderilor țintă $\omega_c$ pe canale, supuse plafoanelor de absorbție.
2. **Ponderea datoriei în valută ($\alpha_{\text{FX}}$):** Actuală la **~55%–57%** (~44–45% EUR, ~10% USD/alte valute; RON la ~43–45%). Modelul monitorizează limita internă de toleranță (de regulă ≤60%) pentru a limita riscul valutar asupra stocului de datorie.
3. **ATM (*Average Time to Maturity*):** Durata medie reziduală până la scadență (țintă MF: menținerea în zona ~7 ani pentru a evita concentrarea excesivă pe termen scurt).
4. **ATR (*Average Time to Refixing*):** Durata medie până la re-stabilirea ratei dobânzii (măsoară viteza cu care o creștere a randamentelor din piață se transmite în factura de dobânzi din buget).
5. **Ponderea datoriei scadente în următoarele 12 luni:** Plafonată prudențial (ex. <15%–20% din stocul total) pentru limitarea riscului de refinanțare.
6. **Acoperirea prin Buffer-ul Trezoreriei:**
   $$\text{Acoperire Buffer}_t = \frac{\text{Buffer}_t}{\text{GFN}_{t+1} / 12} \quad (\text{exprimat în luni de finanțare})$$
   Prag operațional: **~4 luni** în regim normal; **prag de alertă roșie: <2 luni** (când buffer-ul trebuie refăcut chiar și cu costuri de finanțare ridicate).

### 5.4. Bucla Endogenă de Feedback Finanțare ↔ Dobânzi ↔ Deficit și Fluxul Lunar de Trezorerie

În modulul anual, o creștere a deficitului crește $\text{GFN}_t$, care împinge în sus spread-ul suveran (și randamentul marginal intern prin presiunea pe bănci), ceea ce majorează cheltuiala cu dobânzile $\text{Dob}_{t+1}$ în Modulul 4, amplificând deficitul viitor.

În modulul lunar (*nowcasting* și *cash management*), modelul construiește un **profil lunar al necesarului de lichiditate**:
* **Intrări de lichiditate:** Încasările fiscale lunare (cu vârfuri trimestriale la plata impozitului pe profit și în ianuarie/aprilie/iulie/octombrie) + calendarul licitațiilor interne BNR + tranșele FIDELIS/TEZAUR + ferestrele de emisiune Eurobonduri (de obicei T1 și T3) + tranșele UE.
* **Ieșiri de lichiditate:** Salarii și pensii (relativ uniforme lunar), **vârful sezonier de plăți din luna decembrie** (investiții, facturi restante, bunuri și servicii) și **datele exacte ale scadențelor de principal și cupoane** (*rollover peaks*).
* Diferența lunară este absorbită automat de variația $\text{Buffer}_t$ (contul curent general al Trezoreriei în lei și rezerva în valută), semnalând din timp lunile în care sunt necesare pre-finanțări anticipate (*prefunding*).

---

## 6. Reconcilierea Cash ↔ ESA 2010, Reguli Fiscale UE, Sustenabilitatea Datoriei (DSA) și Bucla Macro-Fiscală

### 6.1. Tabela Bridge: Trecerea de la Deficitul Cash la Deficitul ESA 2010

În timp ce Ministerul Finanțelor gestionează execuția lunară și necesarul de finanțare pe **metodologia cash**, Comisia Europeană și Eurostat evaluează România exclusiv pe **metodologia accrual ESA 2010**. Diferența dintre cele două (ex. 2024: **8,65% PIB cash → 9,2%–9,3% PIB ESA**; 2025: **7,65% PIB cash → 7,8%–7,9% PIB ESA**) este modelată printr-un *bridge* explicit cu 5 ajustări:

$$\text{Sold ESA}_t = \text{Sold Cash}_t + \Delta \text{Arierate/Obligații Neplătite}_t + \Delta \text{Ajustare Dobânzi Accrual}_t + \Delta \text{Decalaje Fonduri UE}_t + \Delta \text{Reclasificări Entități \& Capital}_t + \Delta \text{Livrări Militare/Altele}_t$$

* **Arierate și obligații neachitate (conturi de plătit):** Cheltuielile angajate și recepționate până la 31 decembrie (ex. facturi la investiții, concedii medicale neplătite de FNUASS, compensări energie), dar plătite în anul următor, cresc deficitul ESA în anul $t$ și îmbunătățesc relativ ESA în anul $t+1$.
* **Transpunerea dobânzilor pe bază *accrual*:** Dobânzile se înregistrează pe măsură ce se acumulează economic, nu la data plății cuponului (și includ amortizarea discontului/primei de emisiune la titlurile emise sub/peste par!).
* **Decalajele aferente fondurilor UE:** Principiul neutralității UE în ESA impune corelarea temporală a veniturilor din granturi UE cu cheltuielile eligibile din aceeași perioadă (eliminând efectul pre-finanțărilor sau al rambursărilor întârziate care distorsionează soldul cash).
* **Reclasificări de entități și injecții de capital:** Deficitul/surplusul companiilor de stat sau agențiilor reclasificate în sectorul S.13, precum și aporturile de capital la companii în pierdere tratate drept transferuri de capital (cheltuială ESA).
* **Livrări de echipamente militare:** În ESA 2010, achizițiile militare majore se înregistrează la **momentul livrării fizice**, nu la plata avansurilor în numerar (impact semnificativ odată cu creșterea cheltuielilor de apărare spre 2,5% PIB).

### 6.2. Soldul Ajustat Ciclic (CAB) și Regula Cheltuielilor Nete (PBSNTM 2025–2031)

Conform metodologiei Comisiei Europene (**Mourre et al., 2019**), Soldul Ajustat Ciclic ($\text{CAB}_t$) se calculează pornind de la soldul nominal ESA ($\text{BB}_t$) și decalajul de producție ($\text{Output Gap}_t = \frac{Y_t - Y^*_t}{Y^*_t}$):

$$\text{CAB}_t = \frac{\text{BB}_t}{\text{PIB}_t} - \epsilon_{\text{RO}} \cdot \text{Output Gap}_t, \qquad \text{Sold Structural}_t = \text{CAB}_t - \text{One-offs}_t$$

* **Semielasticitatea bugetară a României ($\epsilon_{\text{RO}}$):** Este estimată în jurul valorii de **0,34 – 0,38** (semnificativ sub media UE de ~0,50), din două motive structurale: ponderea redusă a veniturilor fiscale în PIB (~28%–29% vs. >40% media UE) și **VAT Gap-ul de ~30%**, care atenuează răspunsul automat al încasărilor la expansiunea economică.
* **Formula Cheltuielilor Primare Nete (ancora binding a PBSNTM 2025–2031):**
  $$\text{Chelt. Nete}_t = C^{\text{ESA}}_t - \text{Dob}^{\text{ESA}}_t - C^{\text{EU matched}}_t - C^{\text{cofin. nat. UE}}_t - C^{\text{șomaj ciclic}}_t - \text{One-offs}^{\text{chelt}}_t - \text{DRM}_t$$
  unde $\text{DRM}_t$ reprezintă impactul net al măsurilor discreționare pe venituri (creșterile de taxe din Legea nr. 141/2025 sau OUG nr. 89/2025 reduc cheltuiala netă evaluată, creând spațiu bugetar conform regulii UE). Modelul verifică anual dacă:
  $$\frac{\text{Chelt. Nete}_t - \text{Chelt. Nete}_{t-1}}{\text{Chelt. Nete}_{t-1}} \le \bar{g}^{\text{PBSNTM}}_t \quad (\text{medie } \approx 5,2\%/\text{an})$$

### 6.3. Ecuația Dinamicii Datoriei Publice (DSA) și Pragurile Legii nr. 69/2010

Evoluția ponderii datoriei publice brute (metodologie EDP/Maastricht) în PIB ($d_t = \frac{D_t}{\text{PIB}_t}$) urmează ecuația standard descompusă cu risc valutar:

$$d_t - d_{t-1} = \underbrace{\left( \frac{i^{\text{eff}}_t - g^{\text{nom}}_t}{1 + g^{\text{nom}}_t} \right) d_{t-1}}_{\text{Efect „bulgăre de zăpadă” } (i - g)} + \underbrace{\frac{\Delta \text{FX}_t \cdot \alpha_{\text{FX}}}{1 + g^{\text{nom}}_t} d_{t-1}}_{\text{Efect curs valutar (datorie FX ~55\%)}} - \text{pb}_t + \text{sfa}_t$$

unde:
* $i^{\text{eff}}_t = \frac{\text{Dob}^{\text{ESA}}_t}{D_{t-1}}$ este rata efectivă a dobânzii pe stocul de datorie;
* $g^{\text{nom}}_t = (1 + g^{\text{real}}_t)(1 + \pi^{\text{defl}}_t) - 1$ este creșterea nominală a PIB;
* $\text{pb}_t$ este **soldul primar** (Venituri minus Cheltuieli fără dobânzi, ca % din PIB);
* $\text{sfa}_t$ reprezintă **Ajustările Stoc-Flux (*Stock-Flow Adjustments*)**, unde intră explicit **variația Buffer-ului Trezoreriei ($\Delta \text{Buffer}_t / \text{PIB}_t$)**, privatizările, diferențele de curs la sfârșit de an vs. medie anuală și diferențele de preț la emisiuni.

**Pragurile legale naționale (Legea responsabilității fiscal-bugetare nr. 69/2010):**
* **45% PIB:** Raportare obligatorie MF privind justificarea creșterii datoriei;
* **50% PIB:** Înghețarea cheltuielilor de personal (ca % din cheltuieli/PIB) și program de reducere a datoriei;
* **55% PIB:** Înghețarea salariilor din sectorul public și a unor prestații sociale;
* **60% PIB (Pragul Maastricht — depășit în 2026: 60,4% iul. / 61,1% aug.):** Obligația legală de adoptare a unui program de măsuri corective pentru reducerea ponderii datoriei sub 60%, interdicția acordării de noi garanții și restricții stricte asupra cheltuielilor rigide (inclusiv presiunea asupra indexării pensiilor din 2027).

### 6.4. Bucla Endogenă de Feedback Macro-Fiscal (Multiplicatori Fiscali)

Atunci când modelul rulează un scenariu cu măsuri fiscale noi (ex. majorare TVA sau tăiere de investiții), variația soldului structural afectează PIB-ul real prin multiplicatori fiscali calibrați pentru România (economie mică, deschisă, cu propensitate marginală spre consum ridicată și dependență de importuri):

| Instrument Fiscal | Multiplicator pe Termen Scurt ($t$) | Multiplicator Cumulat ($t, t+1$) | Mecanism de Transmisie Specific României |
| :--- | :---: | :---: | :--- |
| **Investiții publice naționale / UE** | $+0,6$ la $+0,9$ | **$+0,8$ la $+1,3$** | Efect ridicat pe capacitatea productivă, dar atenuat pe termen scurt de conținutul de import și blocaje administrative |
| **Cheltuieli de personal & Transferuri sociale** | $+0,5$ la $+0,8$ | $+0,5$ la $+0,9$ | Transmisie rapidă în consumul privat (gospodăriile cu venituri mici/medii au propensitate mare spre consum) |
| **Taxe indirecte (TVA, Accize)** | $-0,4$ la $-0,7$ | **$-0,4$ la $-0,8$** | Eroziune directă a venitului real disponibil prin șoc inflaționist (observat în contracția consumului din 2025–2026) |
| **Taxe directe (Venit, Profit, CAS/CASS)** | $-0,2$ la $-0,5$ | $-0,3$ la $-0,6$ | Impact moderat pe termen scurt asupra ofertei de muncă și investițiilor private |

**Dependența de faza ciclului (*State-dependency*) & Convergența:** Multiplicatorii sunt amplificați cu un factor $(1 + \lambda \cdot \max(0, -\text{Output Gap}_t))$ în recesiune. Bucla macro ↔ fiscal se rezolvă iterativ (algoritm *Gauss-Seidel* în 5–10 iterații până la convergența $|\Delta \text{PIB}^{(k)} - \Delta \text{PIB}^{(k-1)}| < 0,01\%$).

---

## 7. Catalogul Complet al Datelor Necesare și Surselor Oficiale

### 7.1. Inventarul Surselor de Date și al Codurilor Oficiale

| Instituție / Sursă | Dataset / Raport / Cod Oficial | Frecvență | Rol în Model |
| :--- | :--- | :---: | :--- |
| **Ministerul Finanțelor** (`mfinante.gov.ro`) | **Execuția Bugetului General Consolidat** (fișiere XLS/PDF lunare și anuale) | Lunar / Anual | Seriile istorice de venituri și cheltuieli pe capitole/titluri (baza Cash) |
| **Ministerul Finanțelor** (`mfinante.gov.ro`) | **Buletinul Lunar al Datoriei Publice**, Strategia de Administrare a Datoriei Publice, **Planul Anual de Finanțare**, rezultate licitații, **FIDELIS / TEZAUR** | Lunar / Anual | Stoc datorie pe instrumente, valute, maturități, scadențe anuale, buffer Trezorerie, mix intern/extern |
| **Ministerul Finanțelor** (`mfinante.gov.ro`) | **PBSNTM 2025–2031**, Strategia Fiscal-Bugetară, Legile bugetului & rectificările bugetare | Anual / Ad-hoc | Traiectoria cheltuielilor nete, ipoteze legislative și măsuri discreționare ($\Delta \text{Policy}$) |
| **INS – Tempo Online** (`statistici.insse.ro`) | **`CON106I` / `CON106O`** (PIB trimestrial), **`CON103`** (PIB regional) | Trimestrial / Anual | PIB nominal, PIB real, deflator PIB, consum privat, FBCF, EBE |
| **INS – Tempo Online** (`statistici.insse.ro`) | Indicele Prețurilor de Consum (**IPC**), **`FOM`** (salariați și câștig salarial mediu), **`AMG`** (șomaj), **`POP` / `PNS`** (demografie și pensionari) | Lunar / Trimestrial / Anual | Baze impozabile salarii, indexare pensii (VPR), rata inflației, număr pensionari și șomeri |
| **CNSP** (`cnp.ro`) | Prognoza macroeconomică de primăvară / toamnă / rectificare | Semestrial | Ipotezele macro oficiale de *Baseline* (2025–2028+) |
| **BNR** (`bnr.ro`) | Rată politică monetară, ROBOR/IRCC, curba randamentelor titlurilor de stat, **structura deținătorilor de titluri de stat**, **Raportul asupra Stabilității Financiare**, cursuri **EUR/RON** & **USD/RON** | Zilnic / Lunar / Semestrial | Cost marginal de finanțare, capacitatea de absorbție a băncilor (*sovereign-bank nexus*), risc valutar |
| **Eurostat (API SDMX/JSON)** | **`gov_10a_main`** (agregate BGC ESA), **`gov_10dd_edpt1`** (deficit & datorie EDP), **`gov_10q_ggnfa`** (conturi financiare trimestriale), **`gov_10q_ggdebt`**, **`gov_10a_exp`** (COFOG) | Trimestrial / Anual | Baza istorică armonizată ESA 2010, *Cash-ESA bridge* istoric, cheltuieli COFOG |
| **Eurostat / CE** (`ec.europa.eu`) | **`namq_10_gdp`**, **`prc_hicp_midx`**, baza **AMECO** (PIB potențial, Output Gap), Raportul **VAT Gap** | Trimestrial / Anual | Output gap pentru CAB, semielasticități Mourre, VTTL și *compliance gap* |
| **Consiliul Fiscal / ANAF / ASF / MIPE** | Rapoarte Anuale **Consiliul Fiscal** (`consiliulfiscal.ro`), rapoarte **ASF** (active & contribuții Pilon II), **`monitorpnrr.eu`** / MIPE | Trimestrial / Anual | Evaluări *ex-post* ale erorilor de prognoză, cererea Pilonului II, stadiul jaloanelor PNRR și absorbția Coeziunii |
| **Piețe Financiare (Refinitiv / Bloomberg / Investing)** | Randamente Bund 10Y, UST 10Y, curba Eurobonduri România (EUR/USD), **CDS România 5Y** | Zilnic | Calibrarea ecuației de spread suveran și a șocurilor externe |

### 7.2. Recomandări de Preprocesare a Seriilor Istorice

1. **Fereastra istorică optimă:** **2010–2026** (post-criza 2009 și implementarea cadrului fiscal modern), evitând distorsiunile din anii 2000.
2. **Tratarea rupturilor structurale:** Introducerea de variabile *dummy* și ajustări Prest pentru: **2020** (pandemia COVID-19), **2022** (șocul inflaționist/energetic și creșterea deflatorului), **2024** (recalcularea pensiilor și derapajul fiscal) și **2025–2026** (reconfigurarea TVA 21%/11%, eliminarea facilităților fiscale, majorarea impozitului pe dividende).
3. **Desezonalizare și profile lunare (*Nowcasting*):** Aplicarea **X-13ARIMA-SEATS** pe seriile lunare de venituri și cheltuieli pentru a extrage tendința de bază, păstrând separat **profilul ponderilor lunare** (ex. în mod istoric, luna decembrie concentrează 14%–18% din anumite cheltuieli de investiții/bunuri și servicii, generând o accelerare bruscă a deficitului în ultima lună a anului).

---

## 8. Designul Motorului de Scenarii, Analiză de Sensibilitate și Simulare Stocastică

### 8.1. Catalogul Parametrilor de Intrare (Levieri de Scenariu)

Modelul separă complet fișierele de configurație ale scenariilor în 4 categorii de levieri:
* **Macroeconomici:** creștere PIB real, inflație IPC, deflator PIB, câștig salarial mediu, rata șomajului, curs EUR/RON și USD/RON, randamente externe (Bund/UST).
* **Politică Fiscală (Venituri & Cheltuieli):** cote TVA, cote impozit profit/dividende/venit/IMCA/bănci, salariu minim, rată indexare VPR pensii (2027+), rată creștere salarii publice și număr posturi, plafon investiții naționale.
* **Administrare Fiscală & Fonduri UE:** traiectoria $\Delta \text{VAT Gap}$ (digitalizare ANAF), rata de absorbție a granturilor Coeziune 2021–2027 și a împrumuturilor SAFE/IFI.
* **Finanțare & Piețe Financiare:** mixul țintă intern/extern, plafonul de expunere al băncilor locale (*nexus*), șocuri exogene de spread suveran ($\Delta \text{Spread}$), restricții de acces pe piețele externe (luni de închidere a pieței Eurobondurilor), nivelul țintă și regula de activare a **Buffer-ului Trezoreriei**.

### 8.2. Cele 6 Scenarii Predefinite (2026–2031)

| Scenariu | Ipoteze Macro & Fiscale Principale | Ipoteze Finanțare Deficit & Lichiditate | Traiectorie Țintă / Rezultat Așteptat (2027–2031) |
| :--- | :--- | :--- | :--- |
| **1. Baseline (PBSNTM / CNSP-CE)** | PIB real: -0,4% (2026) → +1,9% (2027) → +2,3% (2028–2031); Inflație spre ~4%; Consolidare graduală; VPR indexat moderat din 2027 (~4–5%); Absorbție Coeziune ridicată post-PNRR. | Mix echilibrat intern/extern/IFI (SAFE); spread suveran stabil (~250–280 bps peste Bund); Buffer Trezorerie menținut la ~4 luni GFN; roll-over ordonat. | Deficit ESA coboară treptat de la ~6,3% (2026) spre **<3,0% PIB în 2031**; Datoria se stabilizează în zona **62%–64% PIB**; GFN scade spre ~10% PIB. |
| **2. Stagflație / Recesiune Prelungită** | PIB real negativ/stagnant în 2027 (-0,5% la +0,5%); inflație persistentă (~6%–7%); șomaj în creștere; erodare baze fiscale + activare stabilizatori automați. | BNR menține dobânzile sus; randamente interne 7,5%–8,0%; presiune pe *sovereign-bank nexus* (încetinire creditare privată); GFN rămâne >14% PIB. | Deficit ESA rămâne blocat la **5,5%–6,5% PIB**; efectul $(i - g)$ devine puternic pozitiv → Datoria urcă spre **68%–72% PIB** în 2031. |
| **3. Șoc Financiar, Downgrade Suveran („Junk”) & Stres de Refinanțare** | Șoc extern de risc sau deviație fiscală care declanșează pierderea *investment grade*; depreciere **EUR/RON +8% la +12%**; recesiune indusă de condițiile financiare. | **Spread Eurobonduri +150–250 bps**; **închiderea temporară a pieței externe (6 luni)**; MF consumă din **Buffer-ul Trezoreriei** (scădere spre <2 luni GFN); supra-solicitare bănci interne & retail. | Creștere abruptă a dobânzilor (>3,8%–4,2% PIB); reevaluarea datoriei în valută adaugă ~3–4 pp la Datorie/PIB; necesar de ajustare fiscală de urgență (FMI/UE). |
| **4. Derapaj Fiscal / Relaxare Electorală** | Indexare integrală pensii (>7,3%) + majorări salariale publice >10% în 2027–2028; inversarea creșterilor de taxe; înghețare reforme ANAF. | Emisiuni suplimentare masive; depășirea capacității interne de absorbție → apel forțat la Eurobonduri scumpe; suspendarea/întârzierea tranșelor UE sub EDP. | Deficit ESA re-explodează la **7,0%–8,5% PIB**; încălcare severă a regulii cheltuielilor nete PBSNTM; Datoria depășește **70%–75% PIB** până în 2031. |
| **5. Consolidare Accelerată & Reformă Structurală (Optimist)** | Reducerea **VAT Gap cu -1,5 pp/an** (spre 22% în 2031) prin e-Factura/AI; absorbție >90% Coeziune + SAFE; creștere potențială +2,5%–3,0%/an; disciplină personal spre 8,0% PIB. | Compresie de spread (-70 la -100 bps); scăderea randamentelor interne spre 4,5%–5,0%; extinderea maturității medii (ATM >8 ani); GFN coboară sub 9% PIB. | Deficit ESA coboară sub **3% PIB încă din 2029–2030**; Datoria atinge vârful la ~61,5% și revine **sub 58%–59% PIB în 2031**. |
| **6. Șoc Absorbție Fonduri UE / Cliff Post-PNRR** | Întârzieri în absorbția Coeziunii 2021–2027 după închiderea PNRR (aug. 2026); înlocuirea proiectelor din bani naționali pentru a evita șantiere blocate. | Deficit cash mai mare (pierdere de granturi neutre + finanțare națională a investițiilor); GFN suplimentar acoperit din piața internă/externă. | Investițiile scad de la 7,2% spre ~4,5%–5,0% PIB; creșterea potențială se reduce cu -0,5 pp/an; deficitul crește cu +0,8–1,2 pp PIB dacă statul preia finanțarea. |

### 8.3. Analiza de Sensibilitate (Matricea Șocurilor Izolate / Tornado)

Modelul generează automat o matrice a sensibilităților marginale (*ceteris paribus*, șoc izolat aplicat în anul $t$ și propagat până în $t+2$), măsurând impactul asupra **Deficitului (% PIB)**, **GFN (% PIB)** și **Datoriei (% PIB)**:

| Șoc Izolat (Parametru) | Impact Estimativ pe Deficit ($t$) | Impact Estimativ pe GFN ($t$) | Impact Cumulat pe Datorie ($t+2$) | Mecanism Dominant |
| :--- | :---: | :---: | :---: | :--- |
| **$-1\text{ pp}$ Creștere PIB real** | $-0,35$ la $-0,45\text{ pp}$ PIB | $+0,4$ la $+0,5\text{ pp}$ PIB | $+1,5$ la $+2,0\text{ pp}$ PIB | Eroziune baze fiscale + efect numitor PIB în $(i-g)$ |
| **$+1\text{ pp}$ Inflație (Deflator PIB)** | $+0,10$ la $+0,25\text{ pp}$ PIB (pe termen scurt) | Mic / mixt | $-0,5$ la $-0,8\text{ pp}$ PIB (inițial) | Veniturile nominal cresc instant; pensiile/salariile au lag de indexare, dar dobânzile ulterioare cresc |
| **$+100\text{ bps}$ Randamente noi emisiuni** | $-0,12$ la $-0,18\text{ pp}$ PIB (an 1) | $+0,15\text{ pp}$ PIB | $+0,6$ la $+0,9\text{ pp}$ PIB | Efect gradual pe măsură ce datoria veche (~150 mld./an) se refinanțează la randament nou |
| **$+5\%$ Depreciere EUR/RON** | $-0,10\text{ pp}$ PIB (dobânzi FX) | $+0,3$ la $+0,5\text{ pp}$ PIB | **$+1,6$ la $+1,9\text{ pp}$ PIB** | **Efect direct masiv** pe stocul datoriei în valută (~55% din total) |
| **$+1\text{ pp}$ Cota standard TVA** | $+0,40$ la $+0,50\text{ pp}$ PIB (net de feedback) | $-0,4\text{ pp}$ PIB | $-1,0$ la $-1,2\text{ pp}$ PIB | Venit rapid, parțial erodat de VAT gap (~30%) și contracția consumului |
| **$+1\text{ pp}$ Indexare Pensii (VPR)** | $-0,10$ la $-0,12\text{ pp}$ PIB | $+0,1\text{ pp}$ PIB | $+0,35\text{ pp}$ PIB | Efect permanent cumulativ în baza de cheltuieli rigide |
| **$+1\text{ pp}$ Salarii Sector Public** | $-0,09\text{ pp}$ PIB (net după întoarcerea taxelor) | $+0,09\text{ pp}$ PIB | $+0,30\text{ pp}$ PIB | O parte (~35–40%) se întoarce la buget prin CAS/CASS/Impozit/TVA |

### 8.4. Simularea Stocastică (Monte Carlo & *Fan Charts*)

Pentru a evita iluzia preciziei unei prognoze punctuale, Modulul 8 execută **1.000–5.000 de simulări Monte Carlo** pe orizontul 2026–2031:
1. **Generarea șocurilor corelate:** Se estimează matricea de varianță-covarianță $\Sigma$ din seriile istorice trimestriale ale variabilelor macro-financiare românești ($\Delta \text{PIB real}$, $\pi$, $\Delta \text{FX}$, $\Delta r^{\text{RO}}$, $\Delta \text{Spread}^{\text{EUR}}$) și se aplică **descompunerea Cholesky** ($\Sigma = L L^T$) asupra vectorului de inovații normale $z \sim \mathcal{N}(0, I)$, astfel încât șocurile negative de creștere să fie corelate realist cu deprecierea leului și lărgirea spread-urilor.
2. **Metrici de risc probabilistic generate (*Fan Charts* cu benzi P10–P25–P50–P75–P90):**
   * $P(\text{Datorie Publică} > 65\%\text{ PIB în orizontul 2027–2031})$
   * $P(\text{Deficit ESA} > 3,0\%\text{ PIB în 2031})$ — probabilitatea de neconformare la PBSNTM
   * $P(\text{GFN} > 15\%\text{ PIB})$ — probabilitatea intrării în zona de stres acut de refinanțare
   * $P(\text{Buffer Trezorerie} < 2\text{ luni de GFN})$ — probabilitatea de criză de lichiditate.

---

## 9. Pașii Concreți de Construire a Modelului (Roadmap, Arhitectură Tehnică & Validare)

### 9.1. Stack Tehnic Recomandat (Arhitectură Dual-Layer)

Pentru a combina rigoarea reproductibilității matematice cu accesibilitatea în deciziile financiare și bugetare, se recomandă o arhitectură **Python + Interfață Interactivă (Streamlit & Excel)**:

* **Nucleu de calcul și econometrie:** **Python 3.11+** (`pandas`, `numpy`, `scipy`, `statsmodels`, `scikit-learn`).
* **Validare de schemă și configurare scenarii:** `pydantic` (validarea identităților și tipurilor), `pyyaml` (fișiere de scenarii ușor de auditat).
* **Stocare & Versionare date:** **DuckDB** / **Apache Parquet** pentru seriile istorice și rezultatele Monte Carlo; **Git** pentru controlul versiunilor de cod și al ipotezelor de scenariu.
* **Stratul de prezentare (*Front-end*):**
  * **Dashboard web interactiv (`Streamlit` + `Plotly`)** pentru rularea live a scenariilor, modificarea sliderelor de taxe/cheltuieli/spread și vizualizarea *Fan Charts* și a diagramei *Tornado*;
  * **Export automat Excel (`openpyxl` / `xlsxwriter`)** cu tabele formatate de execuție BGC, Cash-ESA Bridge și plan de finanțare pentru audit intern și raportare executivă.

### 9.2. Structura Recomandată a Proiectului (Directoare și Fișiere)

```text
romania-budget-model/
├── config/
│   ├── macro_baseline.yaml          # Ipoteze CNSP / CE / BNR
│   ├── tax_parameters.yaml          # Cote TVA, CAS, CASS, profit, accize, plafoane
│   ├── expenditure_rules.yaml       # Reguli L360/2023, personal, PNRR/Coeziune
│   ├── financing_plan.yaml          # Mix intern/retail/extern/IFI, plafon bănci, buffer
│   └── scenarios/                   # Cele 6 scenarii predefinite (.yaml)
├── data/
│   ├── raw/                         # Descărcări brute MF (XLS), Eurostat API, INS, BNR
│   └── processed/                   # Serii curățate, ajustate Prest & mapate (.parquet)
├── src/
│   ├── etl/                         # Scripturi ingestie API Eurostat / INS / parser MF
│   ├── models/
│   │   ├── macro_feedback.py        # Multiplicatori fiscali & buclă Gauss-Seidel
│   │   ├── revenues.py              # Ecuații venituri pe componente + VAT Gap
│   │   ├── expenditures.py          # Personal, pensii, bunuri, capital, FEN
│   │   ├── eu_funds.py              # PNRR closeout, Coeziune 2021-2027, SAFE
│   │   ├── financing.py             # GFN, 5 canale, nexus bancar, spread, buffer
│   │   ├── debt_dsa.py              # Stoc valută/maturități, dobânzi, ecuație DSA
│   │   └── cash_esa_bridge.py       # Reconciliere ESA 2010, CAB & Cheltuieli Nete
│   └── scenarios/
│       ├── runner.py                # Motor scenarii & analiza de sensibilitate
│       └── monte_carlo.py           # Simulare stocastică Cholesky
├── app/
│   └── dashboard.py                 # Interfață interactivă Streamlit + export Excel
└── tests/
    ├── test_accounting.py           # Teste identități consolidare, GFN & stoc-flux (eroare 0)
    └── test_backtest.py             # Validare pseudo-out-of-sample 2019-2025
```

### 9.3. Roadmap Etapizat în 6 Faze (12–16 Săptămâni | Opțiune MVP în 4 Săptămâni)

| Faza | Obiectiv & Activități Principale | Livrabil Cheie | Durată (Full / MVP) |
| :--- | :--- | :--- | :---: |
| **Faza 1: ETL & Standardizare Nomenclatoare** | Construirea parser-ului pentru execuțiile lunare BGC (MF), conectarea API Eurostat (`gov_10a_main`, `edpt1`) & INS (`CON106I`), maparea nomenclatoarelor Cash ↔ ESA ↔ COFOG și extragerea structurii de scadențe ale datoriei. | Bază de date istorică curată 2010–2026 în format Parquet/DuckDB + tabel mapare coduri. | 2–3 săpt. (MVP: 1 săpt.) |
| **Faza 2: Analiză Exploratorie & Calibrare Econometrică** | Aplicarea metodei Prest pentru curățarea modificărilor fiscale, estimarea elasticităților pe componente ($\varepsilon_i$), extragerea profilelor sezoniere lunare (X-13) și estimarea ecuației de spread suveran. | Raport de calibrare cu coeficienți, teste de staționaritate și matrice de covarianță Cholesky. | 2–3 săpt. (MVP: 0,5 săpt.) |
| **Faza 3: Nucleul Contabil BGC & Validare *In-Sample*** | Implementarea `revenues.py`, `expenditures.py`, `eu_funds.py` și a regulilor de consolidare Legea 500/2002; verificarea că modelul reproduce istoric (eroare 0) anii 2024 și 2025. | Motor BGC funcțional pe bază lunară (*nowcasting*) și anuală. | 2–3 săpt. (MVP: 1 săpt.) |
| **Faza 4: Modul Finanțare, DSA, Bridge Cash–ESA & Bucla Macro** | Implementarea cuplată a `financing.py` (GFN, 5 canale, nexus bancar, buffer) și `debt_dsa.py` (stoc, dobânzi endogene), alături de `cash_esa_bridge.py`, regula Cheltuielilor Nete și bucla de multiplicatori fiscali. | Sistem închis complet (Buget ↔ Finanțare ↔ Datorie ↔ Macro ↔ Reguli UE). | 3 săpt. (MVP: 1 săpt.) |
| **Faza 5: Motor Scenarii, Monte Carlo & Backtesting** | Configurarea celor 6 scenarii predefinite, a analizei de sensibilitate (Tornado), a simulării Monte Carlo și rularea backtesting-ului *pseudo-out-of-sample* pe 2019–2025. | Suită automatizată de scenarii, *Fan Charts* și raport de acuratețe istorică. | 2 săpt. (MVP: 0,5 săpt.) |
| **Faza 6: Dashboard Interactiv, Guvernanță & Flux Lunar** | Construirea interfeței Streamlit + exportului Excel executiv; implementarea rutinei lunare de actualizare la data de 25–28 a lunii (publicarea execuției MF). | Aplicație operațională + manual de utilizare și flux lunar automatizat. | 1–2 săpt. (MVP: post-MVP) |

*Notă pentru MVP în 4 săptămâni:* Se prioritizează frecvența anuală + *nowcast* simplificat pe anul curent, cu elasticități calibrate din literatură/Consiliul Fiscal și cuplarea directă la modulul de finanțare și DSA, urmând ca estimările econometrice complete și interfața Streamlit extinsă să fie rafinate în Fazele 2 și 6.

### 9.4. Protocol de Validare și Backtesting

Niciun model bugetar nu trebuie utilizat în producție fără trecerea a trei seturi de teste automate (`pytest`):
1. **Teste de identitate contabilă (toleranță $\le 10^{-6}$):**
   * $\text{Venituri BGC} - \text{Cheltuieli BGC} \equiv \text{Sold Cash}$;
   * $\text{GFN}_t \equiv -\text{Sold Cash}_t + \text{Scadențe}_t + \Delta \text{Buffer}_t + \text{Alte op.}$;
   * $\text{Datorie}_t \equiv \text{Datorie}_{t-1} + \text{Emisiuni Brute}_t - \text{Rambursări}_t + \text{Efect FX}_t$.
2. **Backtesting *Pseudo-Out-of-Sample* (2019–2025):** Se rulează modelul pornind doar cu informația disponibilă la începutul fiecărui an $t$ (incluzând șocurile legislative adoptate oficial) și se compară prognoza cu execuția reală folosind **RMSE**, **MAE** și **Bias** (eroarea sistematică) la nivel de total venituri, cheltuieli, TVA, CAS și deficit.
3. **Analiză comparativă cu prognozele oficiale:** Compararea erorilor modelului față de erorile istorice consemnate în rapoartele **Consiliului Fiscal** pentru Legea bugetului inițială (identificarea zonelor de supra-optimism istoric pe venituri sau subestimare pe cheltuieli).

---

## 10. Riscuri Metodologice și Capcane Specifice României (Pitfalls)

1. **Confuzia între Bugetul de Stat și Bugetul General Consolidat (BGC):** Utilizarea datelor doar de la Bugetul de Stat omite BASS (pensiile), FNUASS (sănătatea) și bugetele locale sau dublează transferurile de echilibrare. *Remediu:* Lucrați exclusiv pe BGC consolidat, verificând eliminarea integrală a transferurilor interne.
2. **Ignorarea punții Cash → ESA 2010:** Proiectarea doar a deficitului cash poate sugera conformitate cu ținta UE, în timp ce deficitul ESA (ex. 2024: 9,2–9,3% vs. 8,65% cash) declanșează sancțiuni EDP din cauza arieratelor, dobânzilor accrual sau livrărilor militare. *Remediu:* Raportați întotdeauna ambii indicatori printr-un *bridge* explicit.
3. **Folosirea elasticităților brute fără ajustare pentru modificări fiscale și VAT Gap:** O elasticitate istorică brută a TVA include majorările sau reducerile de cote (24% → 20% → 19% → 21%) și ascunde **VAT Gap-ul de ~30%**. *Remediu:* Curățați seriile prin metoda Prest și modelați separat rata efectivă de conformare.
4. **Confundarea granturilor PNRR/Coeziune cu împrumuturile PNRR/SAFE:** Granturile sunt neutre asupra deficitului ESA la finalizarea proiectelor, pe când **împrumuturile PNRR și SAFE majorează 1:1 atât deficitul, cât și datoria publică** atunci când banii sunt cheltuiți. *Remediu:* Separați strict conturile de grant vs. împrumut în Modulul 4.
5. **Ignorarea efectului de *front-loading* fiscal:** Când o taxă este anunțată din timp (ex. creșterea impozitului pe dividende de la 10% la 16% la 1 ianuarie 2026), contribuabilii accelerează plățile în anul anterior (2025), umflând baza artificial, urmată de o prăbușire temporară în anul următor. *Remediu:* Modelați *timing shifts* ($\Delta \text{Timing}_t$) explicite în jurul modificărilor de cote.
6. **Extropolarea liniară a execuției din primele 9–11 luni (ignorarea vârfului din decembrie):** Execuția la 9 luni (ex. 3,81% PIB în septembrie 2026) nu se înmulțește cu $12/9$; luna decembrie concentrează plăți masive de investiții, regularizări și bunuri/servicii. *Remediu:* Utilizați exclusiv ponderi sezoniere lunare istorice pentru *nowcasting*.
7. **Absența buclei de feedback macro-fiscal:** Presupunerea că majorarea TVA la 21% sau înghețarea pensiilor și salariilor lasă PIB-ul și consumul neschimbate supraestimează încasările bugetare (după cum a demonstrat contracția consumului din 2025–2026). *Remediu:* Rulați iterativ bucla de multiplicatori fiscali.
8. **Aplicarea ratei medii a dobânzii în locul ratei marginale pentru datoria nouă:** Într-un regim de dobânzi ridicate (6%–6,7% RON) și *rollover* masiv (>150 mld. lei/an), costul mediu istoric al datoriei subestimează explozia dobânzilor (+39% în 2025, ~60,8 mld. lei în 2026). *Remediu:* Modelați separat stocul *legacy* pe graficul de scadențe și emisiunile noi la randamente marginale.
9. **Ignorarea constrângerii *sovereign-bank nexus* și a capacității de absorbție internă:** Presupunerea că piața bancară internă (deja la 21%–27% din active în titluri de stat) poate absorbi nelimitat orice creștere de deficit ignoră limitele prudențiale și efectul de *crowding-out*. *Remediu:* Impuneți plafon de expunere bancară în Modulul 5 cu redirecționare automată spre Eurobonduri / randamente mai mari.
10. **Subestimarea riscului de refinanțare (*rollover wall*), a riscului valutar (~55% FX) și a dinamicii Buffer-ului în SFA:** O economie cu GFN ~278,5 mld. lei (~13,5% PIB) și peste jumătate din datorie în valută este extrem de vulnerabilă la șocuri de curs și închideri temporare ale piețelor externe; în plus, refacerea buffer-ului Trezoreriei crește datoria brută chiar dacă deficitul nu se modifică. *Remediu:* Includeți explicit $\Delta \text{Buffer}_t$ atât în ecuația GFN, cât și în ajustările Stock-Flow (SFA) din DSA.
