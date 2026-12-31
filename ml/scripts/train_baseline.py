"""Train a calibrated TF-IDF + LogisticRegression baseline for English or Tamil."""

import argparse
import csv
import json
from pathlib import Path

import joblib
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


def load_csv(path: Path) -> tuple[list[str], list[int]]:
    texts, labels = [], []
    with open(path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            texts.append(row["text"])
            labels.append(int(row["label"]))
    return texts, labels


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", required=True, help="Directory containing train.csv and val.csv")
    parser.add_argument("--lang", required=True, choices=["en", "ta"])
    parser.add_argument("--out", required=True, help="Output artifact directory")
    args = parser.parse_args()

    splits = Path(args.splits)
    X_train, y_train = load_csv(splits / "train.csv")
    X_val, y_val = load_csv(splits / "val.csv")

    analyzer = "char_wb" if args.lang == "ta" else "word"
    ngram_range = (3, 5) if args.lang == "ta" else (1, 2)

    base_pipe = Pipeline(
        [
            ("tfidf", TfidfVectorizer(analyzer=analyzer, ngram_range=ngram_range, max_features=40000, sublinear_tf=True)),
            ("clf", LogisticRegression(C=1.5, max_iter=1000, class_weight="balanced")),
        ]
    )
    base_pipe.fit(X_train, y_train)

    # Calibrate probabilities on held-out validation set (sigmoid / Platt scaling)
    calibrated = CalibratedClassifierCV(base_pipe, method="sigmoid", cv="prefit")
    calibrated.fit(X_val, y_val)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(calibrated, out_dir / "model.joblib")
    meta = {
        "model_name": f"tfidf-logreg-{args.lang}",
        "version": "1.0.0",
        "language": args.lang,
        "analyzer": analyzer,
        "ngram_range": list(ngram_range),
        "calibration": "sigmoid (Platt scaling on val split)",
        "train_size": len(X_train),
        "val_size": len(X_val),
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Saved calibrated baseline model to {out_dir}")


if __name__ == "__main__":
    main()
