# US Sector Risk Lab

Energy lost **44.6%** in the two-month COVID selloff, then gained **64.7%** in 2022. I wanted to see how often a sector that held up in one downturn struggled in another. This project puts four periods side by side and compares them with each industry's long-run risk.

![Drawdown bars and a heatmap of returns across four periods for 12 U.S. industries](sector-risk.svg)

## What came out of the study

I ran the study on **300 months of returns for 12 U.S. industry portfolios**, from January 2000 through December 2024. These figures come from the October 2026 CRSP data vintage distributed by the Kenneth R. French Data Library.

| Question | Observed result |
| --- | --- |
| Which industry had the shallowest full-period drawdown? | Consumer non-durables, **−33.6%** |
| Which had the deepest full-period drawdown? | Business equipment, **−79.6%** |
| Which held up best in the financial-crisis window? | Healthcare, **−24.6%** |
| Which held up best in the COVID window? | Healthcare, **−10.2%** |
| Which had the highest compound annual growth rate? | Retail and wholesale, **10.1%**, with a **−38.0%** max drawdown |

The use case is a portfolio review. An analyst can use the chart to ask what kind of damage a sector-heavy portfolio might have faced under different conditions. Finance students can reproduce the same numbers and check how each metric is calculated. A sector's result depends on the period, and the four windows have different lengths. Read each column as the actual compounded change over that particular period.

## Run it

Download the repository with **Code → Download ZIP** and extract it, or clone it with Git. Open the folder in a terminal. Use Python 3.11 or newer.

**macOS or Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python study.py
```

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe study.py
```

Open the `results` folder. It contains a chart (`sector-risk.png`), a table of long-run risk metrics (`industry-risk.csv`), and a table of selloff returns (`selloff-returns.csv`). The CSVs store returns as decimals, so `-0.25` means a 25% loss.

The script downloads the original ZIP from Dartmouth. If you already have it, run `python study.py --archive path/to/the-original.zip` using the virtual environment's Python. This also makes it possible to keep the exact data vintage locally for later reproduction.

## Read the code in this order

The whole analysis is in [study.py](study.py). Run it once before going through the functions so you know what each block is trying to produce.

### 1. Choose the inputs

`SOURCE` points to Dartmouth's ZIP. `START` and `END` fix the study period. `INDUSTRIES` replaces codes like `BusEq` with names that are readable on the chart. `WINDOWS` holds the event dates. I chose these windows before comparing the rows.

| Window | Months included |
| --- | --- |
| Dot-com selloff | Mar 2000 to Oct 2002 |
| Financial crisis | Oct 2007 to Mar 2009 |
| COVID selloff | Feb to Mar 2020 |
| 2022 calendar year | Jan to Dec 2022 |

### 2. Download and clean the CSV

`load_returns()` opens the ZIP in memory. Dartmouth puts multiple tables in the same CSV, so the function finds the heading for the monthly value-weighted table and reads rows that start with a six-digit month. Pandas turns those rows into a table.

```python
returns = raw.replace([-99.99, -999], float("nan")).sort_index() / 100
months = pd.period_range(START, END, freq="M")
returns = returns.reindex(months)
```

The first line handles Dartmouth's missing flags and converts percentage points to decimals. Reindexing forces one row for every expected month. A blank or invalid value then stops the study, which keeps a data gap from quietly becoming a zero return.

### 3. Turn returns into a wealth line

`wealth_index()` starts each industry at 100, then runs `100 * (1 + returns).cumprod()` down each column. A 10% gain followed by a 10% loss gives `100 × 1.10 × 0.90 = 99`. The starting 100 also makes any loss in the first month visible in the drawdown.

### 4. Calculate long-run risk

`risk_summary()` produces three numbers for each industry.

- **CAGR** converts the total change in wealth into an equivalent yearly growth rate over 25 years.
- **Annualised volatility** calls QuantStats with `periods=12`, because the inputs are monthly. It is the sample standard deviation of monthly returns multiplied by the square root of 12.
- **Max monthly drawdown** uses `wealth / wealth.cummax() - 1`. If the highest value so far is 125 and the current value is 100, that month is 20% below the peak. Taking the minimum finds the deepest drop.

### 5. Compare the four windows

`stress_returns()` takes the same monthly table, slices the dates for each period, and checks that every month is present. QuantStats' `stats.comp(window)` multiplies the monthly growth factors and subtracts one. This gives each industry's return from the beginning of that window to the end.

### 6. Make the chart and save the outputs

`save_chart()` uses Matplotlib. The left panel sorts industries by drawdown. The right panel uses that same row order, so you can follow one industry across all the columns. `main()` puts the steps together and writes the chart and CSVs.

**Try one change while studying.** Set the COVID window to March 2020 only and rerun. Open both versions of `selloff-returns.csv` and compare the Energy and Healthcare rows. You will see exactly which output changes when you edit just the event definition.

## Sources and scope

The public GitHub project used here is [QuantStats](https://github.com/ranaroussi/quantstats), an Apache-2.0 Python library. This case study adds the Dartmouth data reader, a fixed set of stress windows, the cross-industry chart, and the study walkthrough. The [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) supplies the 12 Industry Portfolios. These are value-weighted U.S. research portfolios. Drawdowns are measured at month-end, and historical returns can be revised when the source updates.
