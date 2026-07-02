#!/usr/bin/env bash
set -e

python3 run_indicators.py
python3 run_backtesting.py -m 0 -p 0
python3 run_optimization.py
python3 run_backtesting.py -m 1 -p 1
python3 run_collect_optimization_results.py
python3 run_plot_comparison.py
