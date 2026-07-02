from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


DATE_COLUMNS = ["trading_date", "bar_time", "contract_month", "first_trade_time", "last_trade_time"]


@dataclass(frozen=True)
class StrategyConfig:
    name: str
    setup_col: str
    adx_threshold: float = 20.0
    ema_distance_cap_atr: float = 1.5
    stop_atr_mult: float = 1.0
    target_r_mult: float = 1.0
    initial_capital: float = 500_000_000
    point_value: float = 100_000
    risk_per_trade: float = 0.0025
    daily_loss_limit: float = 0.01
    max_trades_per_day: int = 3
    cooldown_minutes: int = 15
    fee_per_contract_per_side: float = 5_700
    tax_rate_on_notional: float = 0.0


BASELINE_CONFIG = StrategyConfig(
    name="in_sample_backtest",
    setup_col="long_setup",
)

TRIAL_01_CONFIG = StrategyConfig(
    name="trial_01_long_only_dist1_stop125_target15",
    setup_col="trial_long_setup",
    ema_distance_cap_atr=1.0,
    stop_atr_mult=1.25,
    target_r_mult=1.5,
)

OOS_TRIAL_01_CONFIG = StrategyConfig(
    name="trial_01_oos_2025_2026",
    setup_col="trial_long_setup",
    ema_distance_cap_atr=1.0,
    stop_atr_mult=1.25,
    target_r_mult=1.5,
)


def load_market_data(path: Path) -> pd.DataFrame:
    return (
        pd.read_csv(path, parse_dates=DATE_COLUMNS)
        .sort_values("bar_time")
        .reset_index(drop=True)
    )


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy().sort_values("bar_time").reset_index(drop=True)

    new_day = data["trading_date"].ne(data["trading_date"].shift(1))
    data["prev_high"] = data["high"].shift(1)
    data["prev_low"] = data["low"].shift(1)
    data["prev_close"] = data["close"].shift(1)
    data.loc[new_day, ["prev_high", "prev_low", "prev_close"]] = np.nan

    data["ema_50"] = data["close"].ewm(span=50, adjust=False).mean()
    data["ema_120"] = data["close"].ewm(span=120, adjust=False).mean()
    data["ema_50_slope_5"] = data["ema_50"] - data["ema_50"].shift(5)
    data["ema_120_slope_5"] = data["ema_120"] - data["ema_120"].shift(5)

    tr1 = data["high"] - data["low"]
    tr2 = (data["high"] - data["prev_close"]).abs()
    tr3 = (data["low"] - data["prev_close"]).abs()
    data["true_range"] = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    data["atr_14"] = data["true_range"].ewm(alpha=1 / 14, adjust=False).mean()

    up_move = data["high"] - data["prev_high"]
    down_move = data["prev_low"] - data["low"]
    data["plus_dm"] = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    data["minus_dm"] = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    plus_dm_14 = data["plus_dm"].ewm(alpha=1 / 14, adjust=False).mean()
    minus_dm_14 = data["minus_dm"].ewm(alpha=1 / 14, adjust=False).mean()
    data["plus_di_14"] = 100 * plus_dm_14 / data["atr_14"]
    data["minus_di_14"] = 100 * minus_dm_14 / data["atr_14"]

    dx = 100 * (data["plus_di_14"] - data["minus_di_14"]).abs() / (
        data["plus_di_14"] + data["minus_di_14"]
    )
    data["adx_14"] = dx.ewm(alpha=1 / 14, adjust=False).mean()
    data["adx_rising"] = data["adx_14"] > data["adx_14"].shift(1)

    data["plus_di_accel_up"] = data["plus_di_14"] > data["plus_di_14"].shift(1)
    data["minus_di_accel_down"] = data["minus_di_14"] > data["minus_di_14"].shift(1)
    data["close_higher_than_prev"] = data["close"] > data["prev_close"]
    data["close_lower_than_prev"] = data["close"] < data["prev_close"]
    data["breakout_above_prev_high"] = data["close"] > data["prev_high"]
    data["breakdown_below_prev_low"] = data["close"] < data["prev_low"]
    data["distance_above_ema_50_atr"] = (data["close"] - data["ema_50"]) / data["atr_14"]
    data["distance_below_ema_50_atr"] = (data["ema_50"] - data["close"]) / data["atr_14"]
    data["trade_count_sma20"] = data["trade_count"].rolling(20, min_periods=5).mean()
    data["trade_activity_pass"] = data["trade_count"] > data["trade_count_sma20"]

    reset_cols = [
        "plus_di_accel_up",
        "minus_di_accel_down",
        "close_higher_than_prev",
        "close_lower_than_prev",
        "breakout_above_prev_high",
        "breakdown_below_prev_low",
    ]
    data.loc[new_day, reset_cols] = False

    data["long_setup"] = build_long_setup(data, BASELINE_CONFIG)
    data["trial_long_setup"] = build_long_setup(data, TRIAL_01_CONFIG)
    data["short_setup"] = False
    return data


def build_long_setup(data: pd.DataFrame, config: StrategyConfig) -> pd.Series:
    return (
        (data["close"] > data["ema_50"])
        & (data["close"] > data["ema_120"])
        & (data["ema_50"] > data["ema_120"])
        & (data["ema_50_slope_5"] > 0)
        & (data["ema_120_slope_5"] > 0)
        & (data["adx_14"] > config.adx_threshold)
        & data["adx_rising"]
        & (data["plus_di_14"] > data["minus_di_14"])
        & data["plus_di_accel_up"]
        & data["breakout_above_prev_high"]
        & (data["distance_above_ema_50_atr"] <= config.ema_distance_cap_atr)
        & data["trade_activity_pass"]
    )


def run_backtest(data: pd.DataFrame, config: StrategyConfig) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    required_cols = {
        "trading_date",
        "bar_time",
        "tickersymbol",
        "open",
        "high",
        "low",
        "close",
        "atr_14",
        "ema_50",
        config.setup_col,
    }
    missing_cols = sorted(required_cols - set(data.columns))
    if missing_cols:
        raise KeyError(f"Missing columns for backtest: {missing_cols}")

    bt = data.sort_values("bar_time").reset_index(drop=True).copy()
    bt["trading_date"] = pd.to_datetime(bt["trading_date"])
    bt["bar_time"] = pd.to_datetime(bt["bar_time"])

    entry_start_1 = pd.Timestamp("09:30").time()
    entry_end_1 = pd.Timestamp("10:45").time()
    entry_start_2 = pd.Timestamp("13:30").time()
    entry_end_2 = pd.Timestamp("14:10").time()
    force_close_time = pd.Timestamp("14:25").time()

    def is_entry_time(ts: pd.Timestamp) -> bool:
        t = ts.time()
        return (entry_start_1 <= t <= entry_end_1) or (entry_start_2 <= t <= entry_end_2)

    def trading_cost(price: float, contracts: int) -> float:
        fixed_fee = config.fee_per_contract_per_side * contracts
        notional_tax = config.tax_rate_on_notional * price * config.point_value * contracts
        return fixed_fee + notional_tax

    def position_size(equity: float, stop_points: float) -> int:
        if pd.isna(stop_points) or stop_points <= 0:
            return 0
        risk_budget = equity * config.risk_per_trade
        risk_per_contract = stop_points * config.point_value
        return max(int(risk_budget // risk_per_contract), 0)

    def close_leg(position: dict, exit_time: pd.Timestamp, exit_price: float, qty: int, reason: str) -> dict:
        gross_pnl = (exit_price - position["entry_price"]) * config.point_value * qty
        exit_fee = trading_cost(exit_price, qty)
        entry_fee_allocated = position["entry_fee"] * qty / position["initial_contracts"]
        net_pnl = gross_pnl - entry_fee_allocated - exit_fee
        position["remaining_contracts"] -= qty
        return {
            "entry_time": position["entry_time"],
            "exit_time": exit_time,
            "side": "long",
            "tickersymbol": position["tickersymbol"],
            "entry_price": position["entry_price"],
            "exit_price": exit_price,
            "contracts": qty,
            "exit_reason": reason,
            "gross_pnl": gross_pnl,
            "entry_fee_allocated": entry_fee_allocated,
            "exit_fee": exit_fee,
            "net_pnl": net_pnl,
        }

    equity = float(config.initial_capital)
    position = None
    pending_order = None
    current_day = None
    day_start_equity = equity
    trades_today = 0
    last_entry_time = None
    trade_logs = []
    equity_rows = []

    for _, row in bt.iterrows():
        bar_time = row["bar_time"]
        bar_day = row["trading_date"].normalize()

        if current_day is None or bar_day != current_day:
            current_day = bar_day
            day_start_equity = equity
            trades_today = 0
            last_entry_time = None
            pending_order = None
            position = None

        daily_drawdown = (day_start_equity - equity) / day_start_equity if day_start_equity > 0 else 0
        cooldown_pass = last_entry_time is None or (
            bar_time - last_entry_time
        ) >= pd.Timedelta(minutes=config.cooldown_minutes)
        can_trade_today = (
            daily_drawdown < config.daily_loss_limit
            and trades_today < config.max_trades_per_day
            and cooldown_pass
        )

        if position is None and pending_order is not None:
            if bar_day == pending_order["signal_day"] and is_entry_time(bar_time) and can_trade_today:
                entry_price = float(row["open"])
                atr_points = float(pending_order["atr_14"])
                stop_points = config.stop_atr_mult * atr_points
                contracts = position_size(equity, stop_points)
                if contracts > 0:
                    entry_fee = trading_cost(entry_price, contracts)
                    equity -= entry_fee
                    position = {
                        "tickersymbol": row["tickersymbol"],
                        "entry_time": bar_time,
                        "entry_price": entry_price,
                        "initial_contracts": contracts,
                        "remaining_contracts": contracts,
                        "entry_fee": entry_fee,
                        "stop": entry_price - stop_points,
                        "target_1": entry_price + config.target_r_mult * stop_points,
                        "target_1_done": False,
                    }
                    trades_today += 1
                    last_entry_time = bar_time
            pending_order = None

        if position is not None:
            exits = []
            remaining = position["remaining_contracts"]
            stop_hit = row["low"] <= position["stop"]
            target_hit = row["high"] >= position["target_1"]
            trail_hit = position["target_1_done"] and row["close"] < row["ema_50"]

            if stop_hit:
                exits.append(close_leg(position, bar_time, position["stop"], remaining, "stop_loss"))
            else:
                if target_hit and not position["target_1_done"]:
                    qty = min(max(position["initial_contracts"] // 2, 1), position["remaining_contracts"])
                    exits.append(close_leg(position, bar_time, position["target_1"], qty, "target_1"))
                    position["target_1_done"] = True
                    position["stop"] = position["entry_price"]

                if position["remaining_contracts"] > 0 and trail_hit:
                    exits.append(
                        close_leg(
                            position,
                            bar_time,
                            float(row["close"]),
                            position["remaining_contracts"],
                            "ema_50_trailing_exit",
                        )
                    )

                if position["remaining_contracts"] > 0 and bar_time.time() >= force_close_time:
                    exits.append(
                        close_leg(
                            position,
                            bar_time,
                            float(row["close"]),
                            position["remaining_contracts"],
                            "force_close_1425",
                        )
                    )

            for exit_log in exits:
                equity += exit_log["gross_pnl"] - exit_log["exit_fee"]
                trade_logs.append(exit_log)

            if position["remaining_contracts"] <= 0:
                position = None

        if position is None and pending_order is None and can_trade_today and is_entry_time(bar_time):
            if bool(row[config.setup_col]):
                pending_order = {"signal_day": bar_day, "atr_14": row["atr_14"]}

        unrealized = 0.0
        if position is not None:
            unrealized = (
                (float(row["close"]) - position["entry_price"])
                * config.point_value
                * position["remaining_contracts"]
            )

        equity_rows.append(
            {
                "bar_time": bar_time,
                "trading_date": bar_day,
                "equity": equity,
                "equity_with_unrealized": equity + unrealized,
                "trades_today": trades_today,
            }
        )

    trades = pd.DataFrame(trade_logs)
    equity_curve = pd.DataFrame(equity_rows)
    ending_equity = float(equity_curve["equity"].iloc[-1]) if not equity_curve.empty else config.initial_capital
    total_net_pnl = ending_equity - config.initial_capital
    win_rate = np.nan if trades.empty else (trades["net_pnl"] > 0).mean()
    gross_profit = 0.0 if trades.empty else trades.loc[trades["net_pnl"] > 0, "net_pnl"].sum()
    gross_loss = 0.0 if trades.empty else -trades.loc[trades["net_pnl"] < 0, "net_pnl"].sum()
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else np.nan

    summary = {
        "trial_name": config.name,
        "long_setups": int(bt[config.setup_col].sum()),
        "exit_legs": len(trades),
        "ending_equity": ending_equity,
        "net_pnl": total_net_pnl,
        "return_pct": total_net_pnl / config.initial_capital,
        "win_rate_by_exit_leg": win_rate,
        "profit_factor_by_exit_leg": profit_factor,
        "adx_threshold": config.adx_threshold,
        "ema_distance_cap_atr": config.ema_distance_cap_atr,
        "stop_atr_mult": config.stop_atr_mult,
        "target_r_mult": config.target_r_mult,
        "risk_per_trade": config.risk_per_trade,
        "cooldown_minutes": config.cooldown_minutes,
    }
    return trades, equity_curve, summary


def write_backtest_outputs(
    output_dir: Path,
    config: StrategyConfig,
    trades: pd.DataFrame,
    equity_curve: pd.DataFrame,
    summary: dict,
) -> tuple[Path, Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    trades_path = output_dir / f"{config.name}_trades.csv"
    equity_path = output_dir / f"{config.name}_equity_curve.csv"
    summary_path = output_dir / f"{config.name}_summary.csv"
    trades.to_csv(trades_path, index=False)
    equity_curve.to_csv(equity_path, index=False)
    pd.DataFrame([summary]).to_csv(summary_path, index=False)
    return trades_path, equity_path, summary_path


def print_summary(summary: dict) -> None:
    win_rate = summary["win_rate_by_exit_leg"]
    profit_factor = summary["profit_factor_by_exit_leg"]
    print(f"Trial: {summary['trial_name']}")
    print(f"Long setups: {summary['long_setups']:,}")
    print(f"Ending equity: {summary['ending_equity']:,.0f} VND")
    print(f"Net P&L after fees/taxes: {summary['net_pnl']:,.0f} VND")
    print(f"Trade exit legs: {summary['exit_legs']:,}")
    print(f"Win rate by exit leg: {win_rate:.2%}" if not np.isnan(win_rate) else "Win rate: n/a")
    print(f"Profit factor: {profit_factor:.2f}" if not np.isnan(profit_factor) else "Profit factor: n/a")
