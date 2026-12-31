# Machine Learning Pipeline — Datasets, Licences, Training & Evaluation

> **Core Principle (SRS §7.1):** A text classifier learns writing patterns — it cannot prove whether an event happened. In this system, the classifier contributes only a **bounded supporting signal (max weight 0.15)** and can never alone mark content as `Likely Credible` or `Likely False`.

## 1. Candidate Datasets & Licences

Datasets are **not bundled** in this repository. Download them separately and verify their current licence terms before commercial or public deployment.

| Dataset | Language | Typical Licence | Notes & Known Bias |
| :--- | :--- | :--- | :--- |
| **LIAR** (Wang, 2017) | English | Academic / research use (PolitiFact claims) | Short statements (not full articles); US political domain |
| **ISOT Fake News Dataset** (UVic) | English | CC BY 4.0 / Research (verify Kaggle source) | High publisher style leakage (Reuters vs fake blogs) — **must** split by publisher/time |
| **FakeNewsNet** (Shu et al., 2018) | English | Academic / non-commercial | Historical PolitiFact + GossipCop; many URLs defunct |
| **DravidianLangTech / Tamil Fake News** | Tamil | Shared-task academic licence (verify repo) | Smaller volume; recommend supplementing with bilingual fact-check claims annotated by **>= 2 reviewers** |

### Expected CSV Format
Each training/eval CSV passed to the scripts should contain:
- `text` (string): headline or article body
- `label` (int): `0` = false / misleading, `1` = credible / true
- `language` (string): `en` or `ta`
- `publisher` (string, optional): used for leak-free publisher-grouped splitting
- `published_at` (ISO date, optional): used for chronological splitting

## 2. Hosting Memory Budget Check

| Environment | RAM | Recommended Mode |
| :--- | :--- | :--- |
| Render Free / Starter | 512 MB | `MODEL_MODE=baseline` (`TF-IDF + LogisticRegression`, ~180 MB RSS) |
| Render Standard | 2 GB | `MODEL_MODE=baseline` (Transformer mode risks OOM with API + DB driver) |
| Render Pro / AWS `t3.large` | 4–8 GB | `MODEL_MODE=transformer` (`google/muril-base-cased` or `xlm-roberta-base` CPU) |
| AWS `g4dn.xlarge` | 16 GB + T4 GPU | `MODEL_MODE=transformer` (fast training & batch inference) |

## 3. Running Training & Evaluation

```powershell
# 1. Prepare leak-free train/val/test splits (no duplicate articles across splits)
python ml/scripts/prepare_data.py --input ml/data/raw_en.csv --out ml/data/splits_en --lang en
python ml/scripts/prepare_data.py --input ml/data/raw_ta.csv --out ml/data/splits_ta --lang ta

# 2. Train calibrated scikit-learn baselines (separate for EN and TA)
python ml/scripts/train_baseline.py --splits ml/data/splits_en --lang en --out ml/artifacts/baseline_en
python ml/scripts/train_baseline.py --splits ml/data/splits_ta --lang ta --out ml/artifacts/baseline_ta

# 3. Evaluate Precision, Recall, Macro F1, Confusion Matrix & ECE per language
python ml/scripts/evaluate.py --model-dir ml/artifacts/baseline_en --test-csv ml/data/splits_en/test.csv --lang en
python ml/scripts/evaluate.py --model-dir ml/artifacts/baseline_ta --test-csv ml/data/splits_ta/test.csv --lang ta

# 4. (Optional, 4+ GB RAM / GPU) Fine-tune MuRIL or XLM-RoBERTa
python ml/scripts/train_transformer.py --splits ml/data/splits_en --base-model xlm-roberta-base --out ml/artifacts/xlmr_en
python ml/scripts/train_transformer.py --splits ml/data/splits_ta --base-model google/muril-base-cased --out ml/artifacts/muril_ta
```

## 4. SRS Performance Targets (To Be Measured, Not Claimed)

| Metric | English Target | Tamil Target |
| :--- | :--- | :--- |
| Macro F1 (classifier, held-out) | >= 0.80 | >= 0.70 |
| Stance detection Macro F1 | >= 0.75 | >= 0.65 |
| Expected Calibration Error (ECE) | <= 0.10 | <= 0.15 |
| Claim extraction precision | >= 0.75 | >= 0.65 |

## 5. Documented Limitations
- **Breaking news:** Newly emerging events have no published fact-checks yet and will intentionally return `Unverified / Insufficient Evidence`.
- **Tamil data scarcity:** Fewer labelled Tamil benchmarks exist than English; expect higher variance and wider ECE on Tamil until human-reviewed regional data is added.
- **Satire & sarcasm:** Subtle satire without explicit source tags remains challenging for automated stance models.
- **No automatic retraining from user feedback:** All user flags enter an admin review queue first (`FR-FBK-02`).
