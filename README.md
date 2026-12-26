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

The packaged executable bundles the dependency baseline pinned in `requirements.txt`.
Unless a specific version was selected with `--package-ver`, it checks PyPI at startup and
downloads only a newer `finvizfinance` release into the current user's application data
folder. It reuses the cached release when there is no update or the network is unavailable;
it does not reinstall NumPy, pandas, or the other bundled dependencies. A new release is
activated only after its quote module imports successfully against the bundled baseline.

Downloading or updating at runtime requires an internet connection and Python with pip
available on `PATH`, matching the executable's Python version and architecture. The package
is installed in the app's local folder, not globally.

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
`--last-package` forces a fresh download of the latest release. `--package-ver` selects and
caches a specific release; that pinned selection is reused on later launches. With no
version pinned, the executable checks for an update and otherwise uses its local copy. To
use a copy of `finvizfinance` that is already installed or downloaded, pass the directory
containing the `finvizfinance` package:

```text
app.exe --package-path="C:\path\to\site-packages"
```

The path can also point directly to the `finvizfinance` package folder.
`--package-path` applies to that launch only; it does not replace the saved package choice.
Package options are mutually exclusive. In a packaged executable, omitting the options
downloads the latest release if no local copy exists. When running `main.py` directly, the
package available in the active Python environment is used unless a package option is given.

### Building the Windows executable

Build with the same Python version and architecture that will be available on the target
machine. For the 64-bit Python 3.15 environment:

```powershell
py -3.15 -m pip install --upgrade pyinstaller
py -3.15 -m pip install -r requirements.txt
New-Item -ItemType Directory -Force .\temp | Out-Null
py -3.15 -m PyInstaller --noconfirm --clean --onefile --console --name finviz-rsi-scraper --exclude-module finvizfinance --collect-all bs4 --collect-all certifi --collect-all charset_normalizer --collect-all idna --collect-all lxml --collect-all numpy --collect-all pandas --collect-all dateutil --collect-all requests --collect-all soupsieve --collect-all typing_extensions --collect-all tzdata --collect-all urllib3 --distpath .\output --workpath .\temp\build --specpath .\temp .\main.py
```

This collects the binary and dynamic contents of the pinned dependency baseline. The
executable intentionally excludes `finvizfinance` so its locally downloaded release can
take precedence; updates install with `--no-deps` and cannot replace the bundled NumPy or
other binary dependencies.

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
