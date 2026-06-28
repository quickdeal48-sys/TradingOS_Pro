#!/usr/bin/env python3
"""
TradingOS ETL Dispatcher
Version 1.1

Scans the TradingOS data lake and identifies datasets
using configs/datasets.yaml.

Usage

python etl_dispatcher.py
python etl_dispatcher.py bhavcopy
python etl_dispatcher.py india_vix
python etl_dispatcher.py week52
python etl_dispatcher.py security_master
"""

from pathlib import Path
from fnmatch import fnmatch
import yaml
import sys

# -------------------------------------------------------------

ROOT = Path("/mnt/e/ATUL+srn+book")

CONFIG = (
    Path(__file__).resolve().parent.parent
    / "configs"
    / "datasets.yaml"
)

# -------------------------------------------------------------


def load_config():
    """Load dataset configuration."""

    with open(CONFIG, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# -------------------------------------------------------------


def identify_dataset(relative_path, config):
    """
    Returns

        dataset_name
        loader_name

    or

        None, None
    """

    rel = relative_path.as_posix()

    for dataset, info in config.items():

        include = info.get("include", [])
        exclude = info.get("exclude", [])

        matched = False

        for pattern in include:

            if fnmatch(rel, pattern):
                matched = True
                break

        if not matched:
            continue

        for pattern in exclude:

            if fnmatch(rel, pattern):
                return None, None

        return dataset, info["loader"]

    return None, None


# -------------------------------------------------------------


def scan(config, requested_dataset=None):

    summary = {}

    for path in ROOT.rglob("*"):

        if not path.is_file():
            continue

        rel = path.relative_to(ROOT)

        dataset, loader = identify_dataset(rel, config)

        if dataset is None:
            continue

        if requested_dataset:

            if dataset != requested_dataset:
                continue

        summary.setdefault(dataset, []).append(path)

    return summary


# -------------------------------------------------------------


def print_summary(summary, requested_dataset=None):

    print()

    print("TradingOS ETL Dispatcher")

    print("=" * 45)

    if requested_dataset:
        print(f"Dataset Summary ({requested_dataset})")
    else:
        print("Dataset Summary")

    print("-" * 45)

    if not summary:

        print("No matching files found.")

        return

    for dataset in sorted(summary):

        files = sorted(summary[dataset])

        print(f"{dataset:<20} {len(files):>6}")

    print("-" * 45)

    total = sum(len(v) for v in summary.values())

    print(f"Total matched files : {total}")

    print()


# -------------------------------------------------------------


def main():

    config = load_config()

    requested_dataset = None

    if len(sys.argv) > 1:

        requested_dataset = sys.argv[1].lower()

        if requested_dataset not in config:

            print()

            print("Unknown dataset")

            print()

            print("Available datasets")

            for d in config:
                print("  ", d)

            print()

            return

    summary = scan(config, requested_dataset)

    print_summary(summary, requested_dataset)


# -------------------------------------------------------------

if __name__ == "__main__":
    main()
