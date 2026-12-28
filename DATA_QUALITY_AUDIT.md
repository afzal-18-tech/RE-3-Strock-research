# Data Quality & Legacy Reconciliation Audit — RE3-Stroke (Path A)

**Source Workbook:** `ICD-10 codes included.xlsx` (sheet `Revised_Data_2021_03_01`, `header=1`)
**Dimensions:** 1,731 rows × 84 columns (23 total worksheets in workbook)
**Audit Date:** 2026-12-25 (verified programmatically via `.venv_re3`, Python 3.14.6, `pandas 3.0.3`, `openpyxl 3.1.5`)

---

## 1. Cohort & Target Label Verification

All 1,731 encounters map cleanly to the three ICD-10 target classes with **zero unmapped codes**:

| Cohort | Filter Criterion | N | Ischemic (`I63*`) | TIA (`G45*`) | Hemorrhagic (`I60*`/`I61*`) |
|---|---|---:|---:|---:|---:|
| Full Workbook | All rows | 1,731 | 1,263 (73.0%) | 314 (18.1%) | 154 (8.9%) |
| **Primary** | `Col E` = `"1 of 1"` (Sep 2015–Jan 2021 visits) | **1,430** | 1,030 (72.0%) | 264 (18.5%) | 136 (9.5%) |
| **Sensitivity** | `Col F` = `"1 of 1"` (Jan 2019–Jan 2021 visits) | **1,521** | 1,096 (72.1%) | 278 (18.3%) | 147 (9.7%) |

**Linkage caveat:** `Col E` contains **15** entries labeled `"1 of 1 (same name)"` and `Col F` contains **4** entries labeled `"1 of 1 (same name)"`. Because exact string matching (`== "1 of 1"`) is used, those ambiguous same-name rows are excluded from both Primary and Sensitivity cohorts. No explicit patient identifier exists in the workbook.

---

## 2. Verified Source-Data Quality Issues

### 2.1 Unparsed Admission Dates (`238 / 1,430` in Primary)
- **Full (`N=1,731`):** 0 true nulls; 1,440 `datetime` values (range `2019-01-02` to `2021-01-31`); **291** non-null string annotations unparseable by `pd.to_datetime(..., errors="coerce")`.
- **Primary (`N=1,430`):** 0 true nulls; 1,192 `datetime` values (range `2019-01-02` to `2021-01-28`); **238** non-null unparseable strings (**exact match** to prior report: `238/1,430`).
- **Sensitivity (`N=1,521`):** 0 true nulls; 1,268 `datetime` values; **253** non-null unparseable strings.
- **Root cause:** Manual curator annotations appended to dates, e.g., `'6/24/2020 (actually 6/23/2020)'`, `'7/10/2020 (actually 7/9/2020)'`, `'11/30/2019 (Actually 11/29/2019)'`.
- **Contrast:** `Enc - Discharge Date` parses cleanly in **1,731 / 1,731** (100%) rows.

### 2.2 Left/Right-Censored HbA1c Strings & `AIC` Category Inconsistencies
- **`Hemoglobin A1C (%)` non-numeric values (identical counts in Full & Primary):**
  - `'not avail'`: 742 (Full) / 591 (Primary)
  - `'<3.8'`: **3** rows
  - `'<3.5'`: **1** row
  - `'>14.0'`: **1** row
  - Numeric range: `4.2%–15.6%` (median `6.1%` Full, `6.0%` Primary; 984 numeric Full / 834 numeric Primary).
- **`AIC (N;Normal, H;High)` category inconsistencies:**
  1. **Critical censoring bug in source workbook:** All 5 censored strings—including **`'<3.5'` (n=1)** and **`'<3.8'` (n=3)**—are coded as **`'H'` (High)** alongside `'>14.0'` (n=1).
  2. **Non-ADA cutoff:** Numeric `AIC` uses a `6.0%` / `6.1%` split (`N`: `4.2–6.0%`, n=484 Full / 434 Primary; `H`: `6.1–15.6%`, n=500 Full / 400 Primary). Relative to standard ADA thresholds:
     - `5.7%–6.0%` labeled `'N'` (not prediabetic/elevated): **190** (Full) / **168** (Primary).
     - `6.1%–6.4%` labeled `'H'` (below ADA diabetes threshold `6.5%`): **112** (Full) / **87** (Primary).
     - `>= 6.5%` labeled `'N'`: **0**; `< 5.7%` labeled `'H'`: **0** (excluding censored strings above).

### 2.3 Blood Pressure Category Inconsistencies & Diastolic Extraction Errors
- **Cutoff scheme mismatch:** Source column `Blood Pressure Category Using Systolic` uses legacy **JNC-7** systolic bins rather than **ACC/AHA 2017** bins:
  - Recorded `L`: `63–84` mmHg (n=7 Full / 5 Primary)
  - Recorded `N`: `90–119` mmHg (n=190 Full / 156 Primary)
  - Recorded `E`: `120–139` mmHg (n=397 Full / 333 Primary)
  - Recorded `H1`: `140–159` mmHg (n=534 Full / 448 Primary)
  - Recorded `H2`: `160–179` mmHg (n=392 Full / 304 Primary)
  - Recorded `HC`: `180–262` mmHg (n=208 numeric Full / 181 numeric Primary)
  - Compared against ACC/AHA 2017 (`E`: 120–129, `H1`: 130–139, `H2`: 140–179, `HC`: ≥180), **763 / 1,728** (Full) and **636 / 1,427** (Primary) rows disagree (`H1 → H2`: 534 Full / 448 Primary; `E → H1`: 229 Full / 188 Primary).
- **Orphan category label:** 1 Primary row has `'not avail'` in raw Blood Pressure, Systolic Extraction, and Diastolic Extraction yet is labeled **`HC`** (Hypertensive Crisis).
- **Diastolic extraction typos (all in Primary `1 of 1`):**
  - Raw `'172/990'` → `Diastolic Extraction = 990`
  - Raw `'214/779'` → `Diastolic Extraction = 779`
  - Raw `'150/120 '` → `Diastolic Extraction = 20` (dropped leading digit)
- **Systolic / Diastolic non-numeric:** `'not avail'` (n=3 in both Full and Primary).

### 2.4 Extreme Blood Glucose (`1,207 mg/dL`)
- **Verified maximum:** **`1,207 mg/dL`** (Primary `1 of 1`, ICD-10 `I63.50`, `Glucose Category = 'H'`, `Hemoglobin A1C = 'not avail'`).
- **Distribution:**
  - Full (`N=1,731`): 1,718 numeric (`'not avail'`: 13); min `44.0`, p99 `419.6`, max `1,207.0`; `>= 500`: 6 rows; `>= 600`: 4 rows (`1207, 754, 725, 710`).
  - Primary (`N=1,430`): 1,418 numeric (`'not avail'`: 12); min `44.0`, p99 `402.3`, max `1,207.0`; `>= 500`: 4 rows; `>= 600`: 3 rows (`1207, 754, 710`). Note `725` is visit `"1 of 2"`.

### 2.5 Additional Pipeline-Critical Data Findings & Patch Status
1. **`NIHSS` string coercion bug in `re3_pathA_full_pipeline.py` — FIXED (Patch 1):**
   - Column `' NIHSS (use Neurology consult but also in EDIS under Assessment)'` contains **1,731 / 1,731** formatted text strings (e.g., `'NIHSS = 0'`, `'NIHSS =  3'`, `'NHISS = 1'` [typo], `'NIHSS = unknown'` [n=82]).
   - Pre-patch, line 136 applied `pd.to_numeric(..., errors="coerce")`, turning 100% of NIHSS values to `NaN` (emitting 54 masked `SimpleImputer` `UserWarning`s and dropping NIHSS signal completely).
   - **Patch 1 (applied):** Regex extraction (`r"(\d+)"`) now recovers **1,649 / 1,731** (Full), **1,362 / 1,430** (Primary; `0–40`, median `2.0`, 68 null), and **1,444 / 1,521** (Sensitivity; `0–40`, median `2.0`, 77 null). Unmasked `SimpleImputer` warnings dropped **`54 → 0`**, and `NIHSS` is now the `#1` SHAP feature (`0.4547`).
2. **`XGBoost` class imbalance — FIXED (Patch 2):**
   - Pre-patch, `XGBoost` ran unweighted, collapsing to majority-class predictions (`F1_Hemorrhagic = 0.0000` on Primary).
   - **Patch 2 (applied):** `compute_sample_weight("balanced", y_fold_tr)` is now computed strictly inside each `StratifiedKFold` training fold and on the full dev fit for `XGBoost` (`Primary M7 Hem F1: 0.0000 → 0.3288`, `CV Macro-F1: 0.3802 → 0.5258`).
3. **Troponin I left-censoring:** 1,383 / 1,731 rows are censored strings (`'<0.05'`: 1,123; `'<0.06'`: 260) plus 152 `'not avail'`, leaving only 196 numeric values coerced into `re3_pathA_full_pipeline.py`.
4. **Blood Cholesterol censoring & HDL outlier:** `Blood Cholesterol` has 1 `'<50'` string (plus 172 `'not avail'`). `HDL (mg/dL)` contains one extreme outlier: **`556 mg/dL`** (Primary `1 of 1`, Total Cholesterol `228`, LDL `140`).
5. **Encounter-type / Post-triage leakage check on `re3_pathA_full_pipeline.py`:**
   - **Excluded (good):** `Enc - Patient Type Desc` (`Inpatient`: 1,379 / `Outpatient`: 352), `Enc - Admission Type Desc`, `Enc - Discharge Date`, `Enc - Discharge Status Desc`, `Enc - Discharge Disposition Desc`, `Calendar Days in Hospital`, `Expired Yes or No`, `Final NIHSS`, `Final Last Known Well`, `tPA (alteplase)`, `Evidence of Bleed following tPA`, `Covid 2020`, `Enc - Primary ICD10 Surgical Procedure Desc`, and `Enc - Primary ICD10 Diagnosis Desc`.
   - **Caveat:** `M7_Broad_Unverified` features (`Blood Glucose`, `Cholesterol`, `LDL`, `HDL`, `Hemoglobin A1C`, `Troponin I`, `LAST KNOWN WELL`, `Lab Evidence of Drug Panel`) and `NIHSS` do **not** have collection timestamps proving strictly pre-triage availability—keep clearly labeled as *"Unverified"*.
   - **Strict in-fold preprocessing verified:** `ColumnTransformer` wraps `SimpleImputer(strategy="median", add_indicator=True)` (+ optional `StandardScaler`) for numerics and `SimpleImputer(strategy="constant", fill_value="Missing")` + `OneHotEncoder(min_frequency=10, handle_unknown="ignore")` for categoricals inside every `Pipeline` fit/CV fold. Zero pre-CV feature selection exists.

---

## 3. Legacy Folder & Archive Reconciliation

Workspace scan across **554** files (excluding `.venv_re3/`):
- **0-byte stub files:** **0** found.
- **`- Copy` duplicate files:** **138** found across legacy folders (do NOT cite or mix into canonical outputs):
  - `__pycache__`: 18
  - `scripts`: 16
  - `manuscript/figures`: 15
  - `results/metrics`: 14
  - `results/tables`: 12
  - `src`: 12
  - `results/audit`: 12
  - `data/derived`: 6
  - `results/robustness`: 5
  - `tests`: 5
  - `results/shap`: 4
  - `results/cohort`: 3
  - `.pytest_cache`: 3
  - `data/processed`: 2
  - `config`: 2
  - `cache` (`.pytest_cache/v/cache`): 2
  - `docs`: 2
  - root (`environment - Copy.yml`, `_- Copy.gitignore`): 2
  - `logs`: 1
  - `results/calibration`: 1
  - `data/raw` (`StrokeDataRepositoryV3 - Copy.xlsx`): 1
- **Legacy zip archives present (read-only/isolated):**
  - `RE3_Stroke_Complete_Research_Package.zip` (617,124 bytes)
  - `RE3_Stroke_Final_Paper_Evidence_Package.zip` (1,528,454 bytes)
  - *(Note: `Stroke_Event_Classification_Research.zip` mentioned in prompt was NOT present in workspace.)*
- **Pre-existing Path A baseline CSVs:** `re3_pathA_benchmark_results.csv`, `re3_pathA_calibration_audit.csv`, and `re3_pathA_feature_importance.csv` were NOT present in workspace.
- **OneDrive cloud-only (unhydrated) stubs:** **24** files carry OneDrive offline/recall attributes (e.g., `LICENSE_OR_DATA_ACCESS_NOTES.md`, legacy `results/audit/*`, `results/cohort/*`, `results/shap/shap_global.csv`, `.pytest_cache/*`, `tests/__pycache__/*`) and cannot be read offline.
- **Canonical output directory:** Only `re3_pathA_outputs/` (and its curated copy in `re3_release/`) is canonical for Track 1 / Path A results.
