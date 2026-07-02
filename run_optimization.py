from pathlib import Path

import pandas as pd

from src.vn30f_momentum import (
    BASELINE_CONFIG,
    TRIAL_01_CONFIG,
    compute_indicators,
    load_market_data,
    print_summary,
    run_backtest,
    write_backtest_outputs,
)


def main() -> None:
    processed_dir = Path("processed_data")
    in_sample = load_market_data(processed_dir / "in-sample_data.csv")
    data = compute_indicators(in_sample)

    baseline_trades, baseline_equity, baseline_summary = run_backtest(data, BASELINE_CONFIG)
    trial_trades, trial_equity, trial_summary = run_backtest(data, TRIAL_01_CONFIG)

    write_backtest_outputs(processed_dir, BASELINE_CONFIG, baseline_trades, baseline_equity, baseline_summary)
    write_backtest_outputs(processed_dir, TRIAL_01_CONFIG, trial_trades, trial_equity, trial_summary)

    optimization_log = pd.DataFrame([baseline_summary, trial_summary])
    optimization_log.to_csv(processed_dir / "optimization_log.csv", index=False)

    print("Baseline")
    print_summary(baseline_summary)
    print()
    print("Optimized Trial 01")
    print_summary(trial_summary)
    print(f"Wrote optimization log: {processed_dir / 'optimization_log.csv'}")


if __name__ == "__main__":
    main()
