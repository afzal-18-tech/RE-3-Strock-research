# Title Decision Gate: Native SHAP Additive Integrity Audit (Post-Patch Canonical Run)

**Date:** 2026-12-25
**Pipeline:** `re3_pathA_full_pipeline.py` (2-bug patched: `NIHSS` regex parsing + in-fold balanced `sample_weight` for `XGBoost`)
**Model Audited:** Primary Cohort (`N = 1,430`), `M7_Broad_Unverified`, native `LightGBM 4.7.0`, `shap 0.52.0`
**Test Matrix:** `X_test_tx` shape `(286, 132)`

---

## 1. Gate Threshold & Verified Results

**Requirement:** Max absolute reconstruction error across all three classes (`Hemorrhagic`, `Ischemic`, `TIA`) strictly `< 1e-10` without SHAP runtime warnings:

$$\max_i \left|\sum_{j=1}^{132} \phi_{i,j}^{(c)} + \mathbb{E}[f_c] - f_c(x_i)\right| < 10^{-10}$$

| Class Index | Class | Expected Value (Base Margin) | Max Absolute Error | `< 1e-10` | `< 1e-12` |
|---:|---|---:|---:|:---:|:---:|
| 0 | `Hemorrhagic` | `-2.3858794023697296` | `4.440892e-15` | PASS | PASS |
| 1 | `Ischemic` | `-0.5793299485892395` | `1.776357e-15` | PASS | PASS |
| 2 | `TIA` | `-1.5619966443099444` | `5.329071e-15` | PASS | PASS |
| **Overall** | **All 3 classes** | — | **`5.329071e-15`** (`5.329e-15`) | **PASS** | **PASS** |

- **SHAP execution warnings (`TreeExplainer` / `shap_values` / `raw_score`):** **`0`** (verified with `warnings.simplefilter("always")`).
- **`SimpleImputer` all-NaN warnings:** **`0`** (down from **`54`** pre-patch after fixing `NIHSS` regex extraction).
- **Remaining non-SHAP warnings when unmasked:**
  - `3× PendingDeprecationWarning` on `import shap` from `matplotlib 3.11` (`red_blue.set_bad` / `set_over` / `set_under` in `shap/plots/colors/_colors.py`) — cosmetic colormap import only, no effect on SHAP values.
  - Non-fatal Windows 11 `joblib/externals/loky` stderr traceback probing deprecated `wmic CPU Get NumberOfCores /Format:csv`.

---

## 2. Top Global SHAP Features (Mean `|SHAP|`)

1. `num__ NIHSS (use Neurology consult but also in EDIS under Assessment)` — **`0.4547`**
2. `num__missingindicator_Hemoglobin A1C (%)` — **`0.2192`**
3. `num__HDL (mg/dL)` — **`0.1845`**
4. `num__Systolic Extraction` — **`0.1784`**
5. `num__Blood Glucose (mg/dL)` — **`0.1216`**

`num__missingindicator_ NIHSS ...` ranks #13 (`0.0418`), reflecting the 68 true unparseable/unknown NIHSS entries in Primary (`N=1,430`).

---

## 3. Title Gate Decision

**DECISION: PASS (with standard clinical-proxy framing) — `"Explainable"` / `"SHAP"` MAY remain in the conference title.**

- Exact floating-point additivity passes across all three classes (`max error = 5.329e-15 < 1e-10` and `< 1e-12`) with **0** SHAP runtime warnings and **0** `SimpleImputer` warnings.
- Clinical severity (`NIHSS`) is now the dominant `#1` predictor (`0.4547`, >2× the `#2` feature), and `M7_Broad_Unverified` `LightGBM` outperforms `Missingness_Only_M7` on every evaluation metric (`Macro-F1 0.5070 vs 0.3490`, `BalAcc 0.5403 vs 0.4577`, `Hem F1 0.3279 vs 0.2992`, `TIA F1 0.4412 vs 0.0274`).
- **Editorial caveat:** Because `num__missingindicator_Hemoglobin A1C (%)` remains `#2` (`0.2192`) and `M7` labs/LKW/drug panel/NIHSS lack exact collection timestamps proving strictly pre-triage availability, retain explicit *"retrospective / unverified-timing"* framing rather than claiming causal or validated triage deployment.
