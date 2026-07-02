from pathlib import Path

import pandas as pd


def classify_sample(trial_name: str) -> str:
    if "oos" in trial_name or "out_of_sample" in trial_name:
        return "out_of_sample"
    if trial_name == "in_sample_backtest":
        return "in_sample_baseline"
    return "in_sample_optimization"


def main() -> None:
    processed_dir = Path("processed_data")
    output_path = processed_dir / "optimization_results.csv"

    summary_paths = sorted(processed_dir.glob("*_summary.csv"))
    rows = []

    for path in summary_paths:
        if path.name == output_path.name:
            continue

        summary = pd.read_csv(path)
        if summary.empty or "trial_name" not in summary.columns:
            continue

        summary = summary.copy()
        summary.insert(0, "source_file", path.name)
        summary.insert(1, "sample_type", summary["trial_name"].map(classify_sample))
        rows.append(summary)

    if not rows:
        raise FileNotFoundError("No *_summary.csv files found in processed_data.")

    results = pd.concat(rows, ignore_index=True, sort=False)
    preferred_cols = [
        "source_file",
        "sample_type",
        "trial_name",
        "long_setups",
        "exit_legs",
        "ending_equity",
        "net_pnl",
        "return_pct",
        "win_rate_by_exit_leg",
        "profit_factor_by_exit_leg",
        "adx_threshold",
        "ema_distance_cap_atr",
        "stop_atr_mult",
        "target_r_mult",
        "risk_per_trade",
        "cooldown_minutes",
    ]
    ordered_cols = [col for col in preferred_cols if col in results.columns]
    remaining_cols = [col for col in results.columns if col not in ordered_cols]
    results = results[ordered_cols + remaining_cols]

    sample_order = {
        "in_sample_baseline": 0,
        "in_sample_optimization": 1,
        "out_of_sample": 2,
    }
    results["_sample_order"] = results["sample_type"].map(sample_order).fillna(99)
    results = results.sort_values(["_sample_order", "trial_name"]).drop(columns="_sample_order")

    results.to_csv(output_path, index=False)
    print(f"Wrote consolidated optimization results: {output_path}")
    print(results[["sample_type", "trial_name", "ending_equity", "net_pnl", "exit_legs"]])


if __name__ == "__main__":
    main()
