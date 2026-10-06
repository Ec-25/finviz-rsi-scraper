# Finviz RSI Scraper

A simple Python script that retrieves the **RSI (14)** indicator for a list of stock tickers using the `finvizfinance` library and exports the results to a CSV file.

## Features

* Reads stock tickers from a CSV file.
* Retrieves the **RSI (14)** value for each ticker from Finviz.
* Exports the results as a semicolon-separated CSV.
* Handles missing or unavailable RSI values gracefully.
* Includes a temporary workaround for the current `finvizfinance` issue (see `PATCH_FINVIZFINANCE.md`).

## Requirements

* Python 3.10+
* Internet connection

Install the required dependency:

```bash
pip install -r requirements.txt
```

## Important

The pinned `finvizfinance` version may become incompatible when Finviz changes its website.
The application can install a newer release into the current user's application data folder
without changing the packaged executable or the project's Python environment.

For example, with Python:

```bash
python main.py --last-package
python main.py --package-ver=1.6.0
```

With the packaged Windows executable, use the same options:

```text
app.exe --last-package
app.exe --package-ver=1.6.0
```

The selected release is saved for later launches and is used by the scraper immediately.
Updating requires Python and pip to be available on `PATH` when running the packaged
executable. To use a copy of `finvizfinance` that is already installed or downloaded, pass
the directory containing the `finvizfinance` package:

```text
app.exe --package-path="C:\path\to\site-packages"
```

The path can also point directly to the `finvizfinance` package folder.
`--package-path` applies to that launch only; it does not replace the saved package choice.
Package options are mutually exclusive. With no package option, the application uses the
saved release if one was installed, otherwise it uses the package available in its Python
environment.

## Input

Create a file named:

```text
tickers.csv
```

using semicolons (`;`) as separators.

Example:

```text
AAPL;MSFT;TSLA
```

The repository includes a sample file:

```text
tickers.example.csv
```

Simply rename or copy it to `tickers.csv`.

## Running

Execute:

```bash
python main.py
```

## Output

A CSV file named like:

```text
results_YYYY-MM-DD_HH-MM.csv
```

Example:

```text
ticker;rsi
AAL;77.35
AAP;57.57
AAPL;37.15
ABBV;73.39
ABEV;55.37
BPA11;?
```

A value of `?` indicates that the RSI could not be retrieved for that ticker.

## Project Structure

```text
.
├── main.py
├── requirements.txt
├── tickers.example.csv
├── PATCH_FINVIZFINANCE.md
├── LICENSE
└── README.md
```

## Dependency

This project uses:

* `finvizfinance`

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.
