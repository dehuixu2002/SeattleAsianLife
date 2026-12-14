# Reproduce the technology review

This separate experiment compares three libraries on the same eight synthetic place rows
and four pre-linked inspection rows. Run from this directory in a fresh environment.
The December 14, 2026 rerun used Python 3.14.2. These versions are isolated from the
guide's Python 3.10, 3.12 and 3.13 test matrix.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python review.py all
```

The script trims IDs and names, normalizes categories, parses dollar amounts,
drops missing IDs, keeps the first duplicate and left-joins on the synthetic ID.
It compares every row against [expected.csv](expected.csv), writes each passing
engine's CSV and prints JSON. A missing dependency or mismatch exits nonzero.

The team archive supplied the input and expected CSVs and the comparison script.
Its saved log only covered Pandas. We formatted the script, added docstrings and
made the equality check run even under optimized Python. [results.json](results.json)
records the new three-engine run. The task measures correctness on this fixture.
It does not measure speed, memory or cross-source entity resolution. The guide
uses separate matching and duplicate rules for real places.
