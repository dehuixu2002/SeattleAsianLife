# SeattleAsianLife

## Contributors

- [dehuixu2002](https://github.com/dehuixu2002)
- [EvanFan1213](https://github.com/EvanFan1213)
- [xinyz62](https://github.com/xinyz62)
- [Yan15T](https://github.com/Yan15T)

## UW discovery prototype

Use Python 3.10 or newer. From the repository root, install the package and export the browser demo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m SeattleAsianLife.discovery uw-discovery.html
```

Open `uw-discovery.html` in your browser. Try Chinese cuisine and a $15 budget, then select the result to see the unmatched-inspection state. Clear the budget to compare two branches with the same name and different inspection histories.

The sample listings, prices, and inspections are fictional. The package joins the two included CSV files by normalized name and address during export. The page filters the resulting listings in the browser. The interactive map loads Leaflet and OpenStreetMap online.

### Open the local website

After installation, run `seattle-asian-life`. To run directly from the repository in Ubuntu without installing, use `PYTHONPATH=src python3 -m SeattleAsianLife.app`. The command opens your browser and prints the local address. Press Ctrl+C in the terminal to stop the server.
