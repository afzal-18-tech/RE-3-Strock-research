# RE3-Stroke (Path A): Leak-Free Retrospective Encounter-Level Benchmark

Release bundle prepared for GitHub / Zenodo archival (BSPC Option C). Contains the runnable benchmark pipeline, pinned dependency manifest, audit documentation, and aggregate evaluation outputs. **No patient-level spreadsheets are redistributed in this package.**

---

## Data Access & Redistribution Notice

This benchmark uses the **Complete Stroke Data Repository V3.0** hosted on Harvard Dataverse:

- **DOI:** `10.7910/DVN/OYNYB4`
- **Workbook:** `ICD-10 codes included.xlsx`
- **Sheet:** `Revised_Data_2021_03_01` (`header=1`; 1,731 rows × 84 columns)

Raw `.xlsx` files (`ICD-10 codes included.xlsx`, `StrokeDataRepositoryV3.xlsx`), local virtual environments (`.venv_re3/`), legacy `.zip` archives, and `- Copy` duplicates are excluded via `.gitignore` unless the Harvard Dataverse Terms tab explicitly permits redistribution.

---

## Cohort Definitions

All 1,731 encounters map with zero unmapped ICD-10 billing codes (`I63*` → `Ischemic`, `G45*` → `TIA`, `I60*`/`I61*` → `Hemorrhagic`):

| Cohort | Filter Column | Criterion | N | Ischemic | TIA | Hemorrhagic |
|---|---|---|---:|---:|---:|---:|
| **Primary** | `Col E` (Visits Sep 2015–Jan 2021) | `"1 of 1"` | **1,430** | 1,030 | 264 | 136 |
| **Sensitivity** | `Col F` (Visits Jan 2019–Jan 2021) | `"1 of 1"` | **1,521** | 1,096 | 278 | 147 |

---

## Contents of `re3_release/`

| File | Description |
|---|---|
| `re3_pathA_full_pipeline.py` | End-to-end leak-free benchmark, post-hoc calibration, missingness baseline, and native `LightGBM` `TreeExplainer` audit (includes Patch 1: `NIHSS` regex parsing, Patch 2: in-fold balanced `sample_weight` for `XGBoost`, and `.to_numpy()` on the Missingness-Only baseline). |
| `requirements.txt` | Exact package versions verified in `.venv_re3` (Windows 11, Python 3.14.6). |
| `README.md` | This guide. |
| `TITLE_GATE_DECISION.md` | Native SHAP additive check results (`max error = 5.329e-15 < 1e-10`, 0 SHAP runtime warnings, 0 `SimpleImputer` warnings) and title decision. |
| `DATA_QUALITY_AUDIT.md` | Programmatically verified source-data quality findings (`238/1,430` unparsed admission dates, HbA1c/AIC censoring and cutoff issues, JNC-7 BP mismatch, `1,207 mg/dL` glucose, `NIHSS` & `XGBoost` patch status, and legacy duplicate reconciliation). |
| `CURATOR_CLARIFICATIONS.md` | Summary of 9 verified dataset curator clarifications (Dec 27, 2026) and requested repository provenance citations (Cureus `#267339`, PLOS Global Public Health `10.1371/journal.pgph.0001933`). |
| `pathA_model_metrics.csv` | Canonical patched benchmark metrics across Primary/Sensitivity cohorts, `M5_Core_NIHSS`, `M7_Broad_Unverified`, `Missingness_Only_M7`, and all 5 models (`LogisticRegression`, `RandomForest`, `ExtraTrees`, `LightGBM`, `XGBoost`) with 800-resample bootstrap 95% CIs. |
| `pathA_calibration_audit.csv` | Post-hoc `sigmoid` (Platt) and `isotonic` calibration audit on Primary `M7_Broad_Unverified` `LightGBM`. |
| `shap_global_importance.csv` | Global mean `|SHAP|` values across 132 transformed features from Primary `M7_Broad_Unverified` `LightGBM` (`#1`: `NIHSS` = `0.4547`). |

---

## Reproduction Instructions (Windows PowerShell)

1. Place `ICD-10 codes included.xlsx` (obtained from Harvard Dataverse `10.7910/DVN/OYNYB4`) in the same directory as `re3_pathA_full_pipeline.py`.
2. Create an isolated environment and install dependencies:
   ```powershell
   python -m venv .venv_re3
   .\.venv_re3\Scripts\pip install -r requirements.txt
   ```
3. Run the benchmark:
   ```powershell
   .\.venv_re3\Scripts\python.exe re3_pathA_full_pipeline.py
   ```
4. Outputs are written to `re3_pathA_outputs/`.

---

## Key Governance & Known Caveats

1. **SHAP Additivity Gate:** Verified **PASS** (`5.329071e-15` max error across all 3 classes; `Hemorrhagic: 4.441e-15`, `Ischemic: 1.776e-15`, `TIA: 5.329e-15`; 0 SHAP runtime warnings; 0 `SimpleImputer` warnings).
2. **Patch 1 — NIHSS Regex Extraction:** `NIHSS` scores are extracted via `r"(\d+)"` prior to numeric coercion (`Primary_N1430`: 1,362/1,430 non-null; `Sensitivity_N1521`: 1,444/1,521 non-null; `#1` SHAP feature at `0.4547`).
3. **Patch 2 — In-Fold Balanced `XGBoost`:** `compute_sample_weight("balanced", y_fold_tr)` is computed strictly inside each `StratifiedKFold` training fold and on the full dev fit (`Primary M7 Hem F1: 0.0000 → 0.3288`, `CV Macro-F1: 0.3802 → 0.5258`).
4. **Post-Hoc Calibration:** Both `sigmoid` and `isotonic` calibration reduce Brier (`0.4899` → `0.3995` / `0.4016`) and `sigmoid` reduces LogLoss (`0.7952` → `0.6809`) on Primary `M7 LightGBM`, but shift argmax predictions toward the majority `Ischemic` class (`Test_BalAcc = 0.3441` / `0.3674`).
5. **No Pre-CV Feature Selection / Strict In-Fold Preprocessing:** All imputers (`SimpleImputer(add_indicator=True)`), scalers, `OneHotEncoder(min_frequency=10, handle_unknown="ignore")`, and `XGBoost` sample weights are fit strictly inside each CV fold and development split.
