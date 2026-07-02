from pathlib import Path

from src.vn30f_momentum import compute_indicators, load_market_data


def main() -> None:
    processed_dir = Path("processed_data")
    input_path = processed_dir / "in-sample_data.csv"
    output_path = processed_dir / "vn30f_front_month_1m_in_sample_2021_2024_with_indicators.csv"

    in_sample = load_market_data(input_path)
    indicators = compute_indicators(in_sample)
    indicators.to_csv(output_path, index=False)

    print(f"Input: {input_path}")
    print(f"Output: {output_path}")
    print(indicators.shape)
    print(indicators[["long_setup", "trial_long_setup", "short_setup"]].sum())


if __name__ == "__main__":
    main()
