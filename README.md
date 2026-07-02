

# Abstract

---
 This project explores a momentum trading strategy for the Vietnam derivatives market using the front-month VN30F1M contract and 1-minute intraday trading data. The strategy identifies long-only breakout opportunities using EMA trend filters, ADX and Directional Movement confirmation, trade-count activity filters, and ATR-based risk management. The workflow focuses on reproducibility: raw data is cleaned into a continuous front-month 1-minute dataset, split into in-sample and out-of-sample periods, optimized only on in-sample data, and then evaluated on a frozen out-of-sample test.

The final MVP demonstrates a complete research pipeline for intraday strategy development, including data preparation, indicator calculation, backtesting with transaction costs, parameter optimization, and performance comparison against a benchmark. The strategy produced positive but limited out-of-sample results, so the project should be interpreted only as a reproducible trading research framework.

# Introduction

---  This project builds a reproducible research pipeline for testing a long-only intraday momentum strategy on the VN30F1M front-month futures contract using 1-minute market data, technical trend filters, and ATR-based risk management.



**Feature**

- [x] Data preparation
- [x] Forming hypothesis and constructing set of rules
- [x] Optimize hyperparameters
- [x] Evaluate backtesting on in-sample and out-of-sample data


**Installation**

- Requirement: pip
- Create and source new virtual environment in the current working directory with command
```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

# Forming Hypothesis
A momentum strategy using EMA trend filters and ADX confirmation can capture intraday upward momentum. 

# Data
The data used is 1-minute VN30F1M front-month data including datetime, open, high, low, close, trade count, and matched volume from 2021-01-15 to 2026-06-23. In particular, the in-sample data is from 2021-01-15 to 2024-12-31 and the out-of-sample data is from 2025-01-01 to 2026-06-23.
## Data Collection
- The data is collected from the Algotrade database and transformed into CSV files. You can download the data through this [Google Drive link](https://drive.google.com/drive/folders/1GLcpnhK_eUb9Qnp_T-4Z_VrZWR1185Ta?hl=vi).





# Implementation

- The command-line workflow is implemented in:
  - `run_indicators.py`
  - `run_backtesting.py`
  - `run_optimization.py`
  - `run_collect_optimization_results.py`
  - `run_all.sh`

- The strategy is a long-only intraday momentum strategy for the VN30F1M front-month futures contract.
- The notebook includes data cleaning, front-month contract selection, 1-minute OHLC aggregation, in-sample/out-of-sample splitting, indicator calculation, backtesting, optimization, and final out-of-sample evaluation.

The final optimized strategy uses the following rule set:

- Trade direction: long-only.
- Entry signal:
  - Price is above EMA 50 and EMA 120.
  - EMA 50 is above EMA 120.
  - EMA 50 and EMA 120 slopes are positive.
  - ADX(14) is above 20 and rising.
  - +DI is above -DI and accelerating upward.
  - Current candle breaks above the previous candle high.
  - Price is not too extended above EMA 50, using an ATR distance filter.
  - Trade activity passes the trade-count filter.
- Risk management:
  - Initial capital: 500,000,000 VND.
  - Stop loss: 1.25 x ATR(14).
  - Target 1: 1.5R, then close partial position and move stop to break-even.
  - Remaining position exits when price closes below EMA 50.
  - Force close at 14:25 to avoid overnight exposure.
  - Maximum 3 trades per day.
  - Daily loss limit: 1% of account equity.

The strategy is long-only, but it still uses sell orders to close existing long positions. It does not open short positions.

# In-sample Backtesting
- You can reproduce by using the command-line scripts step by step.
- The in-sample dataset is stored in:

```
processed_data/in-sample_data.csv
```

- The in-sample indicator dataset is stored in:

```
processed_data/vn30f_front_month_1m_in_sample_2021_2024_with_indicators.csv
```

- To compute the in-sample indicators:

```
python3 run_indicators.py
```

- To run the baseline in-sample backtest:

```
python3 run_backtesting.py -m 0 -p 0
```

where `-m 0` means in-sample mode and `-p 0` means baseline parameters.

## In-sample Backtesting Result
- Baseline in-sample result:
 
| Test | Ending Equity | Net P&L After Fees | Exit Legs | Win Rate |
|------|---------------|--------------------|-----------|----------|
| Baseline long-only strategy | 500,124,026 VND | 124,026 VND | 55 | 43.64% |

# Optimization
- Optimization was performed only on the in-sample dataset to avoid look-ahead bias.
- The optimization focused on improving the original long-only momentum hypothesis while keeping the strategy simple enough for MVP reproducibility.

- Main changes from the baseline:
  - Maximum distance above EMA 50 reduced from 1.5 ATR to 1.0 ATR.
  - Stop loss widened from 1.0 ATR to 1.25 ATR.
  - Target 1 increased from 1.0R to 1.5R.

- To reproduce the optimization comparison:

```
python3 run_optimization.py
```

- To consolidate all baseline, optimization, and out-of-sample summaries into one file:

```
python3 run_collect_optimization_results.py
```

- To run only the backtest with optimization:

```
python3 run_backtesting.py -m 0 -p 1
```

## Optimization Result
- The main consolidated result file is:

```
processed_data/optimization_results.csv
```


| Trial | Long Setups | Ending Equity | Net P&L After Fees | Exit Legs | Win Rate |
|-------|-------------|---------------|--------------------|-----------|----------|
| trial_01_long_only_dist1_stop125_target15 | 34 | 508,731,476 VND | 8,731,476 VND | 15 | 66.67% |

# Out-of-sample Backtesting
- The out-of-sample test uses the frozen Trial 01 parameters.
- No additional optimization was performed on the out-of-sample dataset.
- The out-of-sample raw dataset is stored in:

```
processed_data/out-sample_data.csv
```

- To avoid look-ahead bias, indicators are calculated using only historical bars available before each signal. The out-of-sample test uses the last month of `in-sample_data.csv` as indicator warmup, while signals, trades, equity, and metrics start only from `out-sample_data.csv`.

- To run the frozen out-of-sample backtest:

```
python3 run_backtesting.py -m 1 -p 1
```

- To run the full command-line pipeline:

```
bash run_all.sh
```

## Out-of-sample Backtesting Result
- Frozen Trial 01 out-of-sample result:

| Trial | OOS Period | Long Setups | Ending Equity | Net P&L After Fees | Exit Legs |
|-------|------------|-------------|---------------|--------------------|-----------|
| trial_01_oos_2025_2026 | 2025-01-02 to 2026-06-23 | 14 | 501,727,847 VND | 1,727,847 VND | 2 |

- Performance comparison image:

![VN30F momentum strategy performance comparison](./docs/strategy_performance_comparison.svg)

# Conclusion
This project successfully builds a reproducible MVP pipeline for researching a long-only intraday momentum strategy on VN30F1M. The optimized strategy improved in-sample performance and produced a positive out-of-sample result. However, the out-of-sample trade count is very small, so the result should be treated as an early research finding rather than proof of a robust production trading edge.

# Reference
- Algotrade. *Algorithmic Trading Theory and Practice - A practical guide with applications on the Vietnamese stock market*.
