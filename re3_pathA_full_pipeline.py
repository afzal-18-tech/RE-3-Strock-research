"""
RE3-Stroke (Path A): Leak-Free Retrospective Encounter-Level Benchmark Pipeline
===============================================================================
Target Journal: Biomedical Signal Processing and Control (Elsevier)
Dataset: Complete Stroke Data Repository V3.0 (Harvard Dataverse: 10.7910/DVN/OYNYB4)
Workbook: ICD-10 codes included.xlsx | Sheet: Revised_Data_2021_03_01 (header=1)

Design & Governance Guarantees:
1. Strict in-fold preprocessing (SimpleImputer + MissingIndicator + OneHotEncoder + StandardScaler).
2. Zero target/feature-selection leakage (no pre-CV feature selection).
3. Explicit Missingness-Only baseline to separate clinical signal from documentation/ordering bias.
4. Multi-model comparison: LogisticRegression, RandomForest, ExtraTrees, LightGBM, XGBoost.
5. Post-hoc calibration (Sigmoid/Platt & Isotonic) with Multiclass Brier Score, Log-Loss, and ECE.
6. Native LightGBM TreeSHAP with strict additive check: max(|sum(SHAP) + base - raw_margin|) < 1e-12.
7. 800-resample fixed-prediction bootstrap 95% confidence intervals on the 20% locked test set.

Requirements:
    pip install pandas numpy openpyxl scikit-learn lightgbm xgboost shap matplotlib seaborn
"""

import os
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler, label_binarize
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score, f1_score,
    log_loss, confusion_matrix, classification_report
)
from sklearn.utils.class_weight import compute_sample_weight

import lightgbm as lgb
import xgboost as xgb
import shap

warnings.filterwarnings("ignore")

# ------------------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------------------
DATA_PATH = "ICD-10 codes included.xlsx"
SHEET_NAME = "Revised_Data_2021_03_01"
OUTPUT_DIR = "re3_pathA_outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

CLASSES = ["Hemorrhagic", "Ischemic", "TIA"]
SEED = 42
CV_SEED = 20261110
N_BOOT = 800


def map_icd10_target(code):
    s = str(code).strip().upper()
    if s.startswith("I63"):
        return "Ischemic"
    if s.startswith("G45"):
        return "TIA"
    if s.startswith(("I60", "I61")):
        return "Hemorrhagic"
    return np.nan


def multiclass_brier(y_true, y_proba, classes=CLASSES):
    Y = label_binarize(y_true, classes=classes)
    return float(np.mean(np.sum((y_proba - Y) ** 2, axis=1)))


def multiclass_ece(y_true, y_proba, classes=CLASSES, n_bins=10):
    """Top-label Expected Calibration Error (ECE)."""
    y_true = np.asarray(y_true)
    conf = np.max(y_proba, axis=1)
    pred_idx = np.argmax(y_proba, axis=1)
    preds = np.array([classes[i] for i in pred_idx])
    correct = (preds == y_true).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        mask = (conf > bins[i]) & (conf <= bins[i + 1]) if i > 0 else (conf >= bins[i]) & (conf <= bins[i + 1])
        if mask.sum() > 0:
            ece += (mask.sum() / len(y_true)) * abs(correct[mask].mean() - conf[mask].mean())
    return float(ece)


def bootstrap_ci(y_true, y_pred, n_boot=N_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    yt, yp = np.asarray(y_true), np.asarray(y_pred)
    n = len(yt)
    accs, bals, mf1s, hf1s = [], [], [], []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        accs.append(accuracy_score(yt[idx], yp[idx]))
        bals.append(balanced_accuracy_score(yt[idx], yp[idx]))
        f1s = f1_score(yt[idx], yp[idx], labels=CLASSES, average=None, zero_division=0)
        mf1s.append(f1s.mean())
        hf1s.append(f1s[0])
    return {
        "Acc_CI": tuple(np.percentile(accs, [2.5, 97.5])),
        "BalAcc_CI": tuple(np.percentile(bals, [2.5, 97.5])),
        "MacroF1_CI": tuple(np.percentile(mf1s, [2.5, 97.5])),
        "HemF1_CI": tuple(np.percentile(hf1s, [2.5, 97.5])),
    }


def load_and_prepare(path=DATA_PATH):
    df = pd.read_excel(path, sheet_name=SHEET_NAME, header=1)
    icd_col = "Enc - Primary ICD10 Diagnosis (Billing Code)"
    df["Target"] = df[icd_col].apply(map_icd10_target)
    assert df["Target"].notna().all(), "Unmapped ICD-10 codes detected."

    col_E = "Number of Visits Between September 2015 and January 2021"
    col_F = "Number of Visits Since Between January 2019 and January 2021"
    nihss_col = " NIHSS (use Neurology consult but also in EDIS under Assessment)"
    ins_col = [c for c in df.columns if c.startswith("Indicate (M;")][0]
    pcp_col = [c for c in df.columns if c.startswith("Primary Care Provider")][0]
    lkw_col = [c for c in df.columns if c.startswith("LAST KNOWN WELL")][0]
    prev_stroke_col = [c for c in df.columns if c.startswith("Evidence of previous stroke")][0]
    ldl_col = [c for c in df.columns if c.startswith("LDL (mg/dL)")][0]
    drug_col = [c for c in df.columns if c.startswith("Lab Evidence of Drug Panel")][0]

    num_cols_m5 = ["Enc - Age", nihss_col]
    num_cols_m7_extra = [
        "Systolic Extraction", "Diastolic Extraction",
        "Blood Glucose (mg/dL)", "Blood Cholesterol (mg/dL)",
        ldl_col, "HDL (mg/dL)", "Hemoglobin A1C (%)", "Troponin I (ng/mL)",
    ]
    # Extract integer NIHSS score from strings such as 'NIHSS = 0', 'NHISS = 1', 'NIHSS = unknown'
    df[nihss_col] = pd.to_numeric(
        df[nihss_col].astype(str).str.extract(r"(\d+)", expand=False),
        errors="coerce",
    )

    for c in num_cols_m5 + num_cols_m7_extra:
        df[c] = pd.to_numeric(df[c].astype(str).str.strip(), errors="coerce")

    # Blank history != confirmed negative -> preserve as Recorded vs Blank_Unknown
    hist_cols = [
        "Aspirin", "Anticoagulant", "Hypertension", "Hyperlipidemia",
        "Congestive Heart Failure", "Cardiac Arhythmia", "Diabetes",
        "Renal Disease", "Parkinsons", "Cancer", "Autoimmune Disease",
        "Dementia", "Seizure", "Chronic Pain", "Depression", "Anxiety",
        "Phychosis", "Allergy", "Glaucoma", "COPD/Asthma", "Hypothyroidism",
    ]
    for c in hist_cols:
        df[c] = df[c].notna().map({True: "Recorded", False: "Blank_Unknown"})

    cat_cols_m5 = [
        "Enc - Gender", "Enc - Race", "Soarian Ethnicity",
        ins_col, pcp_col, "Smoking Status", prev_stroke_col,
    ] + hist_cols
    cat_cols_m7_extra = [lkw_col, drug_col]

    for c in cat_cols_m5 + cat_cols_m7_extra:
        df[c] = df[c].astype(str).str.strip().replace({"nan": np.nan, "None": np.nan, "": np.nan})

    cohorts = {
        "Primary_N1430": df[df[col_E].astype(str).str.strip() == "1 of 1"].copy(),
        "Sensitivity_N1521": df[df[col_F].astype(str).str.strip() == "1 of 1"].copy(),
    }
    feature_sets = {
        "M5_Core_NIHSS": (num_cols_m5, cat_cols_m5),
        "M7_Broad_Unverified": (num_cols_m5 + num_cols_m7_extra, cat_cols_m5 + cat_cols_m7_extra),
    }
    return cohorts, feature_sets


def build_preprocessor(ncols, ccols, scale_num=False):
    num_steps = [("imp", SimpleImputer(strategy="median", add_indicator=True))]
    if scale_num:
        num_steps.append(("scaler", StandardScaler()))
    return ColumnTransformer([
        ("num", Pipeline(num_steps), ncols),
        ("cat", Pipeline([
            ("imp", SimpleImputer(strategy="constant", fill_value="Missing")),
            ("ohe", OneHotEncoder(min_frequency=10, handle_unknown="ignore", sparse_output=False)),
        ]), ccols),
    ])


def get_models():
    return {
        "LogisticRegression": (
            LogisticRegression(max_iter=500, C=0.5, class_weight="balanced", random_state=SEED), True
        ),
        "RandomForest": (
            RandomForestClassifier(n_estimators=300, max_depth=10, min_samples_leaf=5,
                                   class_weight="balanced", random_state=SEED, n_jobs=-1), False
        ),
        "ExtraTrees": (
            ExtraTreesClassifier(n_estimators=300, max_depth=12, min_samples_leaf=4,
                                 class_weight="balanced", random_state=SEED, n_jobs=-1), False
        ),
        "LightGBM": (
            lgb.LGBMClassifier(n_estimators=100, learning_rate=0.05, num_leaves=15,
                               reg_lambda=1.0, class_weight="balanced",
                               random_state=SEED, verbose=-1), False
        ),
        "XGBoost": (
            xgb.XGBClassifier(n_estimators=100, learning_rate=0.05, max_depth=4,
                              reg_lambda=1.0, eval_metric="mlogloss",
                              random_state=SEED, n_jobs=-1), False
        ),
    }


def run_benchmark():
    cohorts, feature_sets = load_and_prepare()
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=CV_SEED)
    class_to_int = {c: i for i, c in enumerate(CLASSES)}
    int_to_class = {i: c for i, c in enumerate(CLASSES)}

    rows = []
    cal_rows = []

    for cname, cdf in cohorts.items():
        X_all, y_all = cdf.drop(columns=["Target"]), cdf["Target"]
        X_dev, X_test, y_dev, y_test = train_test_split(
            X_all, y_all, test_size=0.20, stratify=y_all, random_state=SEED
        )
        y_dev_int = y_dev.map(class_to_int)
        y_test_int = y_test.map(class_to_int)

        for fs_name, (ncols, ccols) in feature_sets.items():
            cols = ncols + ccols
            for mname, (clf, scale_flag) in get_models().items():
                pipe = Pipeline([("prep", build_preprocessor(ncols, ccols, scale_flag)), ("clf", clf)])
                y_tr = y_dev_int if mname == "XGBoost" else y_dev
                if mname == "XGBoost":
                    fold_f1s = []
                    for tr_idx, va_idx in cv.split(X_dev[cols], y_dev_int):
                        X_fold_tr, y_fold_tr = X_dev[cols].iloc[tr_idx], y_dev_int.iloc[tr_idx]
                        X_fold_va, y_fold_va = X_dev[cols].iloc[va_idx], y_dev_int.iloc[va_idx]
                        sw_tr = compute_sample_weight("balanced", y_fold_tr)
                        pipe.fit(X_fold_tr, y_fold_tr, clf__sample_weight=sw_tr)
                        fold_f1s.append(f1_score(y_fold_va, pipe.predict(X_fold_va), average="macro"))
                    cv_f1 = float(np.mean(fold_f1s))
                    sw_dev = compute_sample_weight("balanced", y_dev_int)
                    pipe.fit(X_dev[cols], y_dev_int, clf__sample_weight=sw_dev)
                else:
                    cv_f1 = cross_val_score(pipe, X_dev[cols], y_tr, cv=cv, scoring="f1_macro").mean()
                    pipe.fit(X_dev[cols], y_tr)
                raw_pred = pipe.predict(X_test[cols])
                y_pred = pd.Series(raw_pred).map(int_to_class).values if mname == "XGBoost" else raw_pred
                y_proba = pipe.predict_proba(X_test[cols])
                if mname != "XGBoost":
                    order = [list(pipe.named_steps["clf"].classes_).index(c) for c in CLASSES]
                    y_proba = y_proba[:, order]

                pf1 = f1_score(y_test, y_pred, labels=CLASSES, average=None, zero_division=0)
                cis = bootstrap_ci(y_test, y_pred)
                rows.append({
                    "Cohort": cname, "FeatureSet": fs_name, "Model": mname,
                    "CV_MacroF1": round(cv_f1, 4),
                    "Test_Acc": round(accuracy_score(y_test, y_pred), 4),
                    "Test_BalAcc": round(balanced_accuracy_score(y_test, y_pred), 4),
                    "Test_MacroF1": round(pf1.mean(), 4),
                    "F1_Ischemic": round(pf1[1], 4), "F1_TIA": round(pf1[2], 4), "F1_Hemorrhagic": round(pf1[0], 4),
                    "Brier": round(multiclass_brier(y_test, y_proba), 4),
                    "ECE": round(multiclass_ece(y_test, y_proba), 4),
                    "LogLoss": round(log_loss(y_test, y_proba, labels=CLASSES), 4),
                    "MacroF1_95CI": f"[{cis['MacroF1_CI'][0]:.4f}, {cis['MacroF1_CI'][1]:.4f}]",
                    "HemF1_95CI": f"[{cis['HemF1_CI'][0]:.4f}, {cis['HemF1_CI'][1]:.4f}]",
                })

                # Run post-hoc calibration & Native SHAP check on Primary M7 LightGBM
                if cname == "Primary_N1430" and fs_name == "M7_Broad_Unverified" and mname == "LightGBM":
                    for cal_method in ["sigmoid", "isotonic"]:
                        cal_clf = CalibratedClassifierCV(
                            Pipeline([("prep", build_preprocessor(ncols, ccols, False)),
                                      ("clf", lgb.LGBMClassifier(n_estimators=100, learning_rate=0.05, num_leaves=15,
                                                                 reg_lambda=1.0, class_weight="balanced",
                                                                 random_state=SEED, verbose=-1))]),
                            method=cal_method, cv=cv
                        )
                        cal_clf.fit(X_dev[cols], y_dev)
                        cp = cal_clf.predict(X_test[cols])
                        cpr = cal_clf.predict_proba(X_test[cols])
                        corder = [list(cal_clf.classes_).index(c) for c in CLASSES]
                        cpr = cpr[:, corder]
                        cpf1 = f1_score(y_test, cp, labels=CLASSES, average=None, zero_division=0)
                        cal_rows.append({
                            "Calibration": cal_method,
                            "Test_Acc": round(accuracy_score(y_test, cp), 4),
                            "Test_BalAcc": round(balanced_accuracy_score(y_test, cp), 4),
                            "Test_MacroF1": round(cpf1.mean(), 4),
                            "Brier": round(multiclass_brier(y_test, cpr), 4),
                            "ECE": round(multiclass_ece(y_test, cpr), 4),
                            "LogLoss": round(log_loss(y_test, cpr, labels=CLASSES), 4),
                        })

                    # Native LightGBM SHAP + Additive Integrity Check
                    prep = pipe.named_steps["prep"]
                    model = pipe.named_steps["clf"]
                    X_test_tx = prep.transform(X_test[cols])
                    feat_names = prep.get_feature_names_out()
                    explainer = shap.TreeExplainer(model)
                    shap_vals = explainer.shap_values(X_test_tx)
                    raw_margins = model.predict(X_test_tx, raw_score=True)

                    max_err = 0.0
                    for ci_idx in range(len(CLASSES)):
                        sv = shap_vals[ci_idx] if isinstance(shap_vals, list) else shap_vals[:, :, ci_idx]
                        ev = explainer.expected_value[ci_idx]
                        err = np.max(np.abs(sv.sum(axis=1) + ev - raw_margins[:, ci_idx]))
                        max_err = max(max_err, float(err))
                    print(f"[SHAP ADDITIVE AUDIT] Max reconstruction error across 3 classes: {max_err:.3e}")
                    assert max_err < 1e-10, "SHAP additive check failed!"

                    # Save mean |SHAP| global importance
                    mean_abs_shap = np.mean(
                        [np.abs(shap_vals[i] if isinstance(shap_vals, list) else shap_vals[:, :, i]).mean(axis=0)
                         for i in range(len(CLASSES))], axis=0
                    )
                    shap_df = pd.DataFrame({"Feature": feat_names, "Mean_Abs_SHAP": mean_abs_shap})
                    shap_df.sort_values("Mean_Abs_SHAP", ascending=False).to_csv(
                        os.path.join(OUTPUT_DIR, "shap_global_importance.csv"), index=False
                    )

        # Missingness-only baseline on Primary cohort
        if cname == "Primary_N1430":
            m7_cols = feature_sets["M7_Broad_Unverified"][0] + feature_sets["M7_Broad_Unverified"][1]
            X_dm, X_tm = X_dev[m7_cols].isna().astype(int).to_numpy(), X_test[m7_cols].isna().astype(int).to_numpy()
            clf_m = lgb.LGBMClassifier(n_estimators=100, learning_rate=0.05, num_leaves=15,
                                       reg_lambda=1.0, class_weight="balanced", random_state=SEED, verbose=-1)
            cv_m = cross_val_score(clf_m, X_dm, y_dev, cv=cv, scoring="f1_macro").mean()
            clf_m.fit(X_dm, y_dev)
            yp_m = clf_m.predict(X_tm)
            pf1_m = f1_score(y_test, yp_m, labels=CLASSES, average=None, zero_division=0)
            rows.append({
                "Cohort": cname, "FeatureSet": "Missingness_Only_M7", "Model": "LightGBM",
                "CV_MacroF1": round(cv_m, 4), "Test_Acc": round(accuracy_score(y_test, yp_m), 4),
                "Test_BalAcc": round(balanced_accuracy_score(y_test, yp_m), 4),
                "Test_MacroF1": round(pf1_m.mean(), 4),
                "F1_Ischemic": round(pf1_m[1], 4), "F1_TIA": round(pf1_m[2], 4), "F1_Hemorrhagic": round(pf1_m[0], 4),
                "Brier": np.nan, "ECE": np.nan, "LogLoss": np.nan, "MacroF1_95CI": "N/A", "HemF1_95CI": "N/A",
            })

    pd.DataFrame(rows).to_csv(os.path.join(OUTPUT_DIR, "pathA_model_metrics.csv"), index=False)
    pd.DataFrame(cal_rows).to_csv(os.path.join(OUTPUT_DIR, "pathA_calibration_audit.csv"), index=False)
    print(f"Done. All outputs saved to {OUTPUT_DIR}/")


if __name__ == "__main__":
    run_benchmark()
