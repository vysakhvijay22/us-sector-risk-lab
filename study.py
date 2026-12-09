"""Compare long-run risk and selloff performance for 12 U.S. industries."""

import argparse
from io import BytesIO, StringIO
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd
from quantstats import stats

SOURCE = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "12_Industry_Portfolios_CSV.zip"
)
START, END = "2000-01", "2024-12"
INDUSTRIES = {
    "NoDur": "Consumer non-durables",
    "Durbl": "Consumer durables",
    "Manuf": "Manufacturing",
    "Enrgy": "Energy",
    "Chems": "Chemicals",
    "BusEq": "Business equipment",
    "Telcm": "Telecom",
    "Utils": "Utilities",
    "Shops": "Retail & wholesale",
    "Hlth": "Healthcare",
    "Money": "Finance",
    "Other": "Other",
}
WINDOWS = {
    "Dot-com selloff": ("2000-03", "2002-10"),
    "Financial crisis": ("2007-10", "2009-03"),
    "COVID selloff": ("2020-02", "2020-03"),
    "2022 calendar year": ("2022-01", "2022-12"),
}


def load_returns(archive_path=None):
    """Read the first monthly value-weighted table in Dartmouth's ZIP."""
    if archive_path is None:
        with urlopen(SOURCE, timeout=30) as response:
            archive_bytes = response.read()
    else:
        archive_bytes = Path(archive_path).read_bytes()

    with ZipFile(BytesIO(archive_bytes)) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError("Expected one CSV inside the industry ZIP.")
        lines = archive.read(names[0]).decode("utf-8-sig").splitlines()

    marker = "average value weighted returns -- monthly"
    header = next((i + 1 for i, line in enumerate(lines) if line.strip().lower() == marker), None)
    if header is None:
        raise ValueError("Could not find the monthly value-weighted table.")
    rows = [lines[header]]
    for line in lines[header + 1:]:
        if not re.match(r"^\s*\d{6}\s*,", line):
            break
        rows.append(line)

    raw = pd.read_csv(StringIO("\n".join(rows)), index_col=0)
    raw.columns = raw.columns.str.strip()
    if list(raw.columns) != list(INDUSTRIES):
        raise ValueError("The industry columns differ from the expected source format.")
    raw.index = pd.to_datetime(raw.index.astype(str), format="%Y%m").to_period("M")
    if raw.index.has_duplicates:
        raise ValueError("The source contains duplicate months.")

    # Dartmouth publishes percentage points and uses these two missing-value flags.
    returns = raw.replace([-99.99, -999], float("nan")).sort_index() / 100
    months = pd.period_range(START, END, freq="M")
    returns = returns.reindex(months)
    if returns.isna().any().any() or (returns <= -1).any().any():
        raise ValueError("The study period contains a missing or invalid return.")

    returns.index = returns.index.to_timestamp("M")
    return returns.rename(columns=INDUSTRIES)


def wealth_index(returns):
    starting_date = returns.index[0] - pd.offsets.MonthEnd(1)
    start = pd.DataFrame(100.0, index=[starting_date], columns=returns.columns)
    return pd.concat([start, 100 * (1 + returns).cumprod()])


def risk_summary(returns):
    wealth = wealth_index(returns)
    summary = pd.DataFrame({
        "CAGR": (wealth.iloc[-1] / 100) ** (12 / len(returns)) - 1,
        "Annualised volatility": stats.volatility(returns, periods=12, prepare_returns=False),
        "Max monthly drawdown": (wealth / wealth.cummax() - 1).min(),
    })
    return summary.sort_values("Max monthly drawdown", ascending=False)


def stress_returns(returns):
    columns = {}
    for name, (start, end) in WINDOWS.items():
        window = returns.loc[start:end]
        expected = len(pd.period_range(start, end, freq="M"))
        if len(window) != expected:
            raise ValueError(f"Missing months in {name}.")
        columns[name] = stats.comp(window)
    return pd.DataFrame(columns)


def save_chart(summary, stress, destination):
    """Show the long-run drawdown and selloff returns in the same row order."""
    figure, (risk, windows) = plt.subplots(
        1, 2, figsize=(14, 7.8), gridspec_kw={"width_ratios": [1.0, 1.2]}
    )
    figure.patch.set_facecolor("#f6f4ef")
    risk.set_facecolor("#f6f4ef")
    windows.set_facecolor("#f6f4ef")
    order = summary.index
    positions = list(range(len(order)))
    risk.barh(positions, summary.loc[order, "Max monthly drawdown"], color="#27655e")
    risk.set_yticks(positions, order)
    risk.set_ylim(len(order) - 0.5, -0.5)
    risk.xaxis.set_major_formatter(PercentFormatter(1))
    risk.set_title("Worst peak-to-trough loss", loc="left", pad=17)
    risk.grid(False)
    risk.grid(axis="x", alpha=0.2)
    risk.set_axisbelow(True)
    for spine in risk.spines.values():
        spine.set_visible(False)

    grid = stress.loc[order]
    limit = max(grid.abs().to_numpy().max(), 0.01)
    windows.imshow(grid, cmap="RdBu", vmin=-limit, vmax=limit, aspect="auto")
    labels = ["Dot-com", "Financial crisis", "COVID", "2022"]
    windows.set_xticks(range(len(labels)), labels, fontsize=10)
    windows.xaxis.tick_top()
    windows.tick_params(length=0)
    windows.set_yticks([])
    windows.grid(False)
    windows.set_title("Compounded return in each window", loc="left", pad=33)
    for row, values in enumerate(grid.to_numpy()):
        for col, value in enumerate(values):
            ink = "white" if abs(value) >= 0.62 * limit else "#172c30"
            windows.text(col, row, f"{value:+.0%}", ha="center", va="center", color=ink)
    for spine in windows.spines.values():
        spine.set_visible(False)

    figure.suptitle("How 12 U.S. industries handled four selloffs", x=0.06, ha="left",
                    fontsize=22, fontweight="bold", color="#172c30")
    figure.text(0.06, 0.042, "January 2000–December 2024 · Monthly value-weighted returns · Kenneth R. French Data Library",
                fontsize=10, color="#425656")
    figure.subplots_adjust(left=0.19, right=0.97, bottom=0.13, top=0.79, wspace=0.24)
    figure.savefig(destination, dpi=180, facecolor=figure.get_facecolor())
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use a local original ZIP instead of downloading.")
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()

    returns = load_returns(args.archive)
    summary = risk_summary(returns)
    stress = stress_returns(returns)
    args.output.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.output / "industry-risk.csv", float_format="%.8f")
    stress.to_csv(args.output / "selloff-returns.csv", float_format="%.8f")
    save_chart(summary, stress, args.output / "sector-risk.png")

    print(f"Analysed {len(returns)} months for {len(returns.columns)} industries.")
    print(summary.to_string(float_format=lambda value: f"{value:.2%}"))
    print(f"\nSaved the chart and two CSVs to {args.output}/")


if __name__ == "__main__":
    main()
