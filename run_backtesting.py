import argparse
from pathlib import Path

import pandas as pd

from src.vn30f_momentum import (
    BASELINE_CONFIG,
    OOS_TRIAL_01_CONFIG,
    TRIAL_01_CONFIG,
    compute_indicators,
    load_market_data,
    print_summary,
    run_backtest,
    write_backtest_outputs,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run VN30F momentum strategy backtest.")
    parser.add_argument(
        "-m",
        "--mode",
        type=int,
        choices=[0, 1],
        required=True,
        help="0 = in-sample, 1 = out-of-sample",
    )
    parser.add_argument(
        "-p",
        "--params",
        type=int,
        choices=[0, 1],
        default=0,
        help="0 = baseline parameters, 1 = optimized Trial 01 parameters",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    processed_dir = Path("processed_data")

    if args.mode == 0:
        input_path = processed_dir / "in-sample_data.csv"
        data = compute_indicators(load_market_data(input_path))
        config = BASELINE_CONFIG if args.params == 0 else TRIAL_01_CONFIG
    else:
        if args.params == 0:
            raise ValueError("Out-of-sample mode should use frozen optimized parameters: -p 1")
        warmup_start = pd.Timestamp("2024-12-01")
        oos_start = pd.Timestamp("2025-01-01")
        in_sample = load_market_data(processed_dir / "in-sample_data.csv")
        out_sample = load_market_data(processed_dir / "out-sample_data.csv")
        warmup = in_sample[in_sample["bar_time"] >= warmup_start]
        evaluation = out_sample[out_sample["bar_time"] >= oos_start]
        data = compute_indicators(pd.concat([warmup, evaluation], ignore_index=True))
        data = data[data["bar_time"] >= oos_start].reset_index(drop=True)
        config = OOS_TRIAL_01_CONFIG

    trades, equity_curve, summary = run_backtest(data, config)
    paths = write_backtest_outputs(processed_dir, config, trades, equity_curve, summary)
    print_summary(summary)
    print(f"Wrote trades: {paths[0]}")
    print(f"Wrote equity curve: {paths[1]}")
    print(f"Wrote summary: {paths[2]}")


if __name__ == "__main__":
    main()
