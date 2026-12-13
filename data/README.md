# Assessment fuel-price data

Place the CSV supplied by Spotter at `data/fuel-prices-for-be-assessment.csv` before importing stations:

```powershell
python manage.py import_fuel_prices --file data/fuel-prices-for-be-assessment.csv --clear
```

The source file is not duplicated in this repository. The importer filters to US states and removes exact duplicate rows. Coordinates are enriched separately using the Census batch workflow.
