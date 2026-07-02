from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.vn30f_momentum import load_market_data


INITIAL_CAPITAL = 500_000_000


def daily_equity(path: Path, label: str) -> pd.DataFrame:
    equity = pd.read_csv(path, parse_dates=["bar_time", "trading_date"])
    daily = (
        equity.sort_values("bar_time")
        .groupby(equity["bar_time"].dt.date)
        .tail(1)
        .loc[:, ["bar_time", "equity"]]
        .rename(columns={"bar_time": "date", "equity": label})
    )
    daily["date"] = daily["date"].dt.normalize()
    return daily


def line_path(df: pd.DataFrame, x_col: str, y_col: str, x_min: int, x_max: int, y_min: float, y_max: float) -> str:
    width = 1080
    height = 560
    left = 90
    top = 45
    plot_w = width - 150
    plot_h = height - 115

    points = []
    for _, row in df.dropna(subset=[x_col, y_col]).iterrows():
        x_val = int(row[x_col].timestamp())
        y_val = float(row[y_col])
        x = left + (x_val - x_min) / (x_max - x_min) * plot_w
        y = top + (y_max - y_val) / (y_max - y_min) * plot_h
        points.append(f"{x:.2f},{y:.2f}")
    return " ".join(points)


def format_vnd(value: float) -> str:
    return f"{value / 1_000_000:.0f}M"


def main() -> None:
    processed_dir = Path("processed_data")
    output_path = processed_dir / "strategy_performance_comparison.svg"

    baseline = daily_equity(processed_dir / "in_sample_backtest_equity_curve.csv", "baseline_in_sample")
    trial_is = daily_equity(
        processed_dir / "trial_01_long_only_dist1_stop125_target15_equity_curve.csv",
        "trial_01_in_sample",
    )
    trial_oos = daily_equity(
        processed_dir / "trial_01_oos_2025_2026_equity_curve.csv",
        "trial_01_out_of_sample",
    )

    in_sample = load_market_data(processed_dir / "in-sample_data.csv")
    out_sample = load_market_data(processed_dir / "out-sample_data.csv")
    market = pd.concat([in_sample, out_sample], ignore_index=True)
    market_daily = (
        market.sort_values("bar_time")
        .groupby(market["bar_time"].dt.date)
        .tail(1)
        .loc[:, ["bar_time", "close"]]
        .rename(columns={"bar_time": "date", "close": "front_month_close"})
    )
    market_daily["date"] = market_daily["date"].dt.normalize()
    market_daily["front_month_benchmark"] = (
        market_daily["front_month_close"] / market_daily["front_month_close"].iloc[0] * INITIAL_CAPITAL
    )

    all_dates = pd.concat(
        [baseline["date"], trial_is["date"], trial_oos["date"], market_daily["date"]],
        ignore_index=True,
    )
    y_values = pd.concat(
        [
            baseline["baseline_in_sample"],
            trial_is["trial_01_in_sample"],
            trial_oos["trial_01_out_of_sample"],
            market_daily["front_month_benchmark"],
            pd.Series([INITIAL_CAPITAL]),
        ],
        ignore_index=True,
    )

    x_min = int(all_dates.min().timestamp())
    x_max = int(all_dates.max().timestamp())
    y_min = float(y_values.min()) * 0.98
    y_max = float(y_values.max()) * 1.02

    series = [
        ("VN30F front-month benchmark", market_daily, "front_month_benchmark", "#4c78a8"),
        ("Baseline IS", baseline, "baseline_in_sample", "#f58518"),
        ("Trial 01 IS", trial_is, "trial_01_in_sample", "#54a24b"),
        ("Trial 01 OOS", trial_oos, "trial_01_out_of_sample", "#e45756"),
    ]

    width = 1080
    height = 560
    left = 90
    top = 45
    plot_w = width - 150
    plot_h = height - 115
    y_ticks = [y_min + i * (y_max - y_min) / 4 for i in range(5)]
    x_ticks = pd.date_range(all_dates.min(), all_dates.max(), periods=5)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="90" y="28" font-family="Arial" font-size="22" font-weight="700">VN30F Momentum Strategy Performance Comparison</text>',
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" fill="#fafafa" stroke="#ddd"/>',
    ]

    for tick in y_ticks:
        y = top + (y_max - tick) / (y_max - y_min) * plot_h
        parts.append(f'<line x1="{left}" x2="{left + plot_w}" y1="{y:.2f}" y2="{y:.2f}" stroke="#e6e6e6"/>')
        parts.append(
            f'<text x="{left - 12}" y="{y + 4:.2f}" text-anchor="end" font-family="Arial" font-size="12" fill="#555">{format_vnd(tick)}</text>'
        )

    for tick in x_ticks:
        x = left + (int(tick.timestamp()) - x_min) / (x_max - x_min) * plot_w
        parts.append(f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{top + plot_h}" stroke="#f0f0f0"/>')
        parts.append(
            f'<text x="{x:.2f}" y="{top + plot_h + 28}" text-anchor="middle" font-family="Arial" font-size="12" fill="#555">{tick.year}</text>'
        )

    initial_y = top + (y_max - INITIAL_CAPITAL) / (y_max - y_min) * plot_h
    parts.append(
        f'<line x1="{left}" x2="{left + plot_w}" y1="{initial_y:.2f}" y2="{initial_y:.2f}" stroke="#777" stroke-dasharray="6 5"/>'
    )

    for label, df, y_col, color in series:
        points = line_path(df, "date", y_col, x_min, x_max, y_min, y_max)
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.4"/>')

    legend_x = left + plot_w - 260
    legend_y = top + 20
    for i, (label, _, _, color) in enumerate(series):
        y = legend_y + i * 24
        parts.append(f'<line x1="{legend_x}" x2="{legend_x + 24}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x + 32}" y="{y + 4}" font-family="Arial" font-size="13" fill="#333">{label}</text>')
    parts.append(f'<line x1="{legend_x}" x2="{legend_x + 24}" y1="{legend_y + 96}" y2="{legend_y + 96}" stroke="#777" stroke-dasharray="6 5"/>')
    parts.append(f'<text x="{legend_x + 32}" y="{legend_y + 100}" font-family="Arial" font-size="13" fill="#333">Initial capital</text>')

    parts.append(f'<text x="{left + plot_w / 2}" y="{height - 15}" text-anchor="middle" font-family="Arial" font-size="13" fill="#444">Date</text>')
    parts.append(
        f'<text x="18" y="{top + plot_h / 2}" transform="rotate(-90 18 {top + plot_h / 2})" text-anchor="middle" font-family="Arial" font-size="13" fill="#444">VND</text>'
    )
    parts.append("</svg>")

    output_path.write_text("\n".join(parts))
    print(f"Wrote comparison plot: {output_path}")


if __name__ == "__main__":
    main()
