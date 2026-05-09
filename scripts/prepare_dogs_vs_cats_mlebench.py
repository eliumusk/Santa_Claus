#!/usr/bin/env python3
"""Prepare a lightweight MLE-Bench-style dogs-vs-cats dataset.

The official MLE-Bench preparer for `dogs-vs-cats-redux-kernels-edition` only
needs labeled cat/dog training images: it creates a hidden test split and
`answers.csv` from those labels. This script adapts Microsoft's public Cats vs
Dogs archive into the same `prepared/public` + `prepared/private` layout.
"""

from __future__ import annotations

import argparse
import csv
import io
import random
import shutil
import zipfile
from pathlib import Path

from PIL import Image


COMPETITION_ID = "dogs-vs-cats-redux-kernels-edition"


def is_valid_image(data: bytes) -> bool:
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
        return width > 0 and height > 0
    except Exception:
        return False


def load_images(raw_zip: Path) -> list[tuple[str, bytes]]:
    items: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(raw_zip) as zf:
        for name in sorted(zf.namelist()):
            parts = Path(name).parts
            if len(parts) < 3:
                continue
            if parts[-3:-1] == ("PetImages", "Cat") and name.lower().endswith(".jpg"):
                label = "cat"
            elif parts[-3:-1] == ("PetImages", "Dog") and name.lower().endswith(".jpg"):
                label = "dog"
            else:
                continue
            data = zf.read(name)
            if is_valid_image(data):
                items.append((label, data))
    if not items:
        raise RuntimeError(f"No valid cat/dog JPEGs found in {raw_zip}")
    return items


def reset_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def write_zip_from_dir(source: Path, target: Path) -> None:
    if target.exists():
        target.unlink()
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(source.glob("*.jpg")):
            zf.write(file_path, arcname=file_path.name)


def prepare(raw_zip: Path, out_root: Path, metadata_dir: Path | None, test_ratio: float, seed: int) -> Path:
    competition_root = out_root / COMPETITION_ID
    public = competition_root / "prepared" / "public"
    private = competition_root / "prepared" / "private"
    reset_dir(public)
    reset_dir(private)
    train_dir = public / "train"
    test_dir = public / "test"
    train_dir.mkdir()
    test_dir.mkdir()

    images = load_images(raw_zip)
    rng = random.Random(seed)
    rng.shuffle(images)
    test_count = max(1, int(round(len(images) * test_ratio)))
    test_images = images[:test_count]
    train_images = images[test_count:]

    counters = {"cat": 0, "dog": 0}
    for label, data in train_images:
        idx = counters[label]
        counters[label] += 1
        (train_dir / f"{label}.{idx}.jpg").write_bytes(data)

    with (private / "answers.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "label"])
        writer.writeheader()
        for idx, (label, data) in enumerate(test_images, start=1):
            (test_dir / f"{idx}.jpg").write_bytes(data)
            writer.writerow({"id": idx, "label": 1 if label == "dog" else 0})

    with (public / "sample_submission.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "label"])
        writer.writeheader()
        for idx in range(1, len(test_images) + 1):
            writer.writerow({"id": idx, "label": 0.5})

    write_zip_from_dir(train_dir, public / "train.zip")
    write_zip_from_dir(test_dir, public / "test.zip")

    if metadata_dir:
        desc = metadata_dir / "description.md"
        if desc.exists():
            shutil.copy2(desc, public / "description.md")

    print(f"Prepared {COMPETITION_ID}")
    print(f"  train images: {len(train_images)} cat={counters['cat']} dog={counters['dog']}")
    print(f"  test images: {len(test_images)}")
    print(f"  public: {public}")
    print(f"  private: {private}")
    return competition_root


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-zip", required=True)
    parser.add_argument("--out-root", default="data/mle-bench-lite")
    parser.add_argument("--metadata-dir", default="DataMaster-5822/mle-bench/mlebench/competitions/dogs-vs-cats-redux-kernels-edition")
    parser.add_argument("--test-ratio", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    prepare(
        raw_zip=Path(args.raw_zip).expanduser().resolve(),
        out_root=Path(args.out_root).expanduser().resolve(),
        metadata_dir=Path(args.metadata_dir).expanduser().resolve() if args.metadata_dir else None,
        test_ratio=args.test_ratio,
        seed=args.seed,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
