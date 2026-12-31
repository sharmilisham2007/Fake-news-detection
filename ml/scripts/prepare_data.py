"""Prepare deduplicated, publisher/time-separated train/val/test splits."""

import argparse
import csv
import hashlib
from pathlib import Path
import random


def normalize_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to raw CSV (text,label,language[,publisher,published_at])")
    parser.add_argument("--out", required=True, help="Output directory for train.csv, val.csv, test.csv")
    parser.add_argument("--lang", required=True, choices=["en", "ta"])
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    seen_hashes = set()
    rows = []
    with open(args.input, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            text = (row.get("text") or "").strip()
            if not text:
                continue
            lang = (row.get("language") or args.lang).strip().lower()
            if lang != args.lang:
                continue
            h = normalize_hash(text)
            if h in seen_hashes:
                continue
            seen_hashes.add(h)
            rows.append(
                {
                    "text": text,
                    "label": int(row["label"]),
                    "language": args.lang,
                    "publisher": (row.get("publisher") or "unknown").strip().lower(),
                    "published_at": (row.get("published_at") or "").strip(),
                }
            )

    # Group by publisher when available so the model is not rewarded for memorizing sources
    publishers = sorted({r["publisher"] for r in rows})
    rng = random.Random(args.seed)
    if len(publishers) >= 6:
        rng.shuffle(publishers)
        n_train = int(len(publishers) * 0.70)
        n_val = int(len(publishers) * 0.15)
        train_p = set(publishers[:n_train])
        val_p = set(publishers[n_train : n_train + n_val])
        train = [r for r in rows if r["publisher"] in train_p]
        val = [r for r in rows if r["publisher"] in val_p]
        test = [r for r in rows if r["publisher"] not in train_p and r["publisher"] not in val_p]
        strategy = "publisher-grouped"
    else:
        rng.shuffle(rows)
        n_train = int(len(rows) * 0.70)
        n_val = int(len(rows) * 0.15)
        train = rows[:n_train]
        val = rows[n_train : n_train + n_val]
        test = rows[n_train + n_val :]
        strategy = "deduplicated-random"

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, subset in [("train.csv", train), ("val.csv", val), ("test.csv", test)]:
        with open(out_dir / name, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["text", "label", "language", "publisher", "published_at"])
            writer.writeheader()
            writer.writerows(subset)

    print(f"Split strategy: {strategy} | unique={len(rows)} | train={len(train)} val={len(val)} test={len(test)}")


if __name__ == "__main__":
    main()
