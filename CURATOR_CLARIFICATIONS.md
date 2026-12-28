# Curator Clarifications Summary — Complete Stroke Data Repository V3.0

**Dataset:** Complete Stroke Data Repository V3.0 (Crouse Hospital)
**Harvard Dataverse DOI:** `10.7910/DVN/OYNYB4`
**Workbook / Sheet:** `ICD-10 codes included.xlsx` | `Revised_Data_2021_03_01` (`header=1`)
**Clarification Source:** Dr. Evelyn Voura, PhD (Research Coordinator, Crouse Medical Practice)
**Date Received:** December 27, 2026

*(Note: Personal contact information, verbatim email headers, and institutional confidentiality footers have been omitted for public repository hygiene.)*

---

## Summary of Nine Verified Clarifications

| # | Field / Topic | Curator Clarification | Impact on RE3-Stroke (Path A) Methodology |
| ---: | --- | --- | --- |
| **1** | **HbA1c / `AIC` Categories** | The hospital used a `>6.0%` cutoff for "High" at the time of data collection rather than standard ADA `5.7% / 6.5%` thresholds. | Numeric `Hemoglobin A1C (%)` values are used directly in our pipeline rather than the pre-binned `AIC` column, avoiding the source censoring/cutoff inconsistency. |
| **2** | **Blood Pressure Categories & Diastolic Typos** | The original study focused on systolic extraction. Odd diastolic values (`172/990 -> 990`, `214/779 -> 779`, `150/120 -> 20`) reflect apparent chart-entry errors; the single `'not avail'` row labeled `HC` is likely a copy error. | Documented transparently in `DATA_QUALITY_AUDIT.md` and the manuscript limitations as raw source-chart artifacts. |
| **3** | **Previous-Stroke Lookback Window** | Historical patient records were accessible only back to **September 2015**. | Reported explicitly as the lookback floor for *"Evidence of previous stroke-related visits on record"* in Section II-A. |
| **4** | **Blank Comorbidity & Medication Cells** | Interpreted as `"No"` based on documented medication status, with the explicit public-health caveat that uninsured patients may be undiagnosed or untreated. | Supports our conservative encoding of blank cells as `Blank_Unknown` vs. `Recorded` rather than assuming confirmed clinical absence. |
| **5** | **Predictor Timestamps** | In general, values reflect the earliest data captured in the **Emergency Department (ED)**, without exact minute-level collection timestamps. | Enforces honest scope framing: *"earliest ED-documented values without verified pre-imaging or pre-treatment timestamps."* |
| **6** | **Initial vs. Final `Last Known Well` (LKW)** | Initial LKW was the first-pass ED entry; `Final Last Known Well` was derived from the first Neurology notes and treated as the best available value by the original team. | Validates excluding `Final Last Known Well` from early-pass predictive feature sets to prevent post-consult leakage. |
| **7** | **Extreme Glucose (`1,207 mg/dL`) & LDL** | `1,207 mg/dL` is the exact reading recorded in the patient chart. Calculated LDL was used when available (direct otherwise). | Confirms `1,207 mg/dL` is a chart-verified extreme reading rather than a parsing or transcription bug. |
| **8** | **Patient-Level Linkage** | **No** privacy-preserving, custodian-generated unique patient ID mapping exists. | Confirms patient-grouped CV is not possible on the full 1,731-row workbook; validates restricting primary evaluation to single-visit encounters (`Col E = "1 of 1"`, `N = 1,430`; sensitivity `Col F = "1 of 1"`, `N = 1,521`). |
| **9** | **Outcome Adjudication** | Primary ICD-10 diagnosis codes (`I63*`, `G45*`, `I60*`/`I61*`) were assigned by **billing** based on provider notes, without separate clinical adjudication. | Explicitly reported in Limitations: targets represent billing-assigned ICD-10 labels rather than adjudicated neuroimaging diagnoses. |

---

## Requested Provenance Citations

Per Dr. Voura's request, the following two open-access publications associated with the repository should be cited alongside the Harvard Dataverse DOI in the manuscript:

1. **Cureus (Article #267339):** *A Retrospective Analysis of the Underlying Health Status of Patients Treated for Stroke in the Emergency Department of a Community Hospital Situated in a Health Professional Shortage Area.* Available at: https://www.cureus.com/articles/267339
2. **PLOS Global Public Health:** `doi:10.1371/journal.pgph.0001933` (Available at: https://journals.plos.org/globalpublichealth/article?id=10.1371/journal.pgph.0001933)
