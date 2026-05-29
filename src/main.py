from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import argparse

from src.config import DEFAULT_AS_OF_DATE, DEFAULT_RANDOM_SEED, OUTPUT_DIR, RAW_DATA_DIR
from src.generate_data import generate_all_data
from src.pipeline import run_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Financial Data Lineage & Control Framework.")
    parser.add_argument("--as-of-date", default=DEFAULT_AS_OF_DATE, help="Business date for the control run.")
    parser.add_argument("--raw-data-dir", default=str(RAW_DATA_DIR), help="Input directory containing raw CSV datasets.")
    parser.add_argument("--output-dir", default=str(OUTPUT_DIR), help="Output directory for reports.")
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED, help="Random seed for synthetic data generation.")
    parser.add_argument(
        "--regenerate-data",
        action="store_true",
        help="Regenerate synthetic raw data before running controls.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    from pathlib import Path

    raw_data_dir = Path(args.raw_data_dir)
    output_dir = Path(args.output_dir)

    if args.regenerate_data:
        print(f"Generating synthetic financial datasets in {raw_data_dir}...")
        generate_all_data(output_dir=raw_data_dir, as_of_date=args.as_of_date, seed=args.seed)

    print(f"Running controls for as_of_date={args.as_of_date}...")
    outputs = run_pipeline(
        as_of_date=args.as_of_date,
        raw_data_dir=raw_data_dir,
        output_dir=output_dir,
    )

    control_results = outputs["control_results"]
    total_controls = len(control_results)
    passed = int((control_results["status"] == "PASS").sum())
    failed = int((control_results["status"] == "FAIL").sum())

    print("\nPipeline completed.")
    print(f"Total controls run: {total_controls}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Exception records: {len(outputs['exceptions'])}")
    print(f"Reports saved to: {output_dir}")


if __name__ == "__main__":
    main()
