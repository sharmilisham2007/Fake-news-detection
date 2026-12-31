"""Evaluate a saved baseline model on held-out test data: Precision, Recall, F1, Confusion Matrix, ECE."""

import argparse
import csv
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, f1_score


def expected_calibration_error(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(labels)
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (probs >= lo) & (probs < hi if hi < 1.0 else probs <= hi)
        if np.any(mask):
            acc = np.mean(labels[mask] == (probs[mask] >= 0.5).astype(int))
            conf = np.mean(np.where(probs[mask] >= 0.5, probs[mask], 1.0 - probs[mask]))
            ece += (np.sum(mask) / n) * abs(acc - conf)
    return float(ece)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--test-csv", required=True)
    parser.add_argument("--lang", required=True, choices=["en", "ta"])
    args = parser.parse_args()

    texts, labels = [], []
    with open(args.test_csv, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            texts.append(row["text"])
            labels.append(int(row["label"]))

    y_true = np.array(labels)
    model = joblib.load(Path(args.model_dir) / "model.joblib")
    probs = model.predict_proba(texts)[:, 1]
    preds = (probs >= 0.5).astype(int)

    macro_f1 = float(f1_score(y_true, preds, average="macro"))
    ece = expected_calibration_error(probs, y_true)
    cm = confusion_matrix(y_true, preds).tolist()
    report = classification_report(y_true, preds, output_dict=True, zero_division=0)

    target_f1 = 0.80 if args.lang == "en" else 0.70
    target_ece = 0.10 if args.lang == "en" else 0.15

    summary = {
        "language": args.lang,
        "test_size": len(y_true),
        "macro_f1": round(macro_f1, 4),
        "macro_f1_target": target_f1,
        "macro_f1_met": macro_f1 >= target_f1,
        "ece": round(ece, 4),
        "ece_target": target_ece,
        "ece_met": ece <= target_ece,
        "confusion_matrix": cm,
        "per_class": report,
    }
    print(json.dumps(summary, indent=2))
    out_path = Path(args.model_dir) / f"eval_{args.lang}.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
