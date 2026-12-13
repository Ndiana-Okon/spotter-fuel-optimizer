# Assessment fuel-price data

The supplied Spotter dataset is stored at `data/fuel-prices-for-be-assessment.csv`.

Import it with:

```powershell
python manage.py import_fuel_prices --file data/fuel-prices-for-be-assessment.csv --clear
```

The CSV contains fuel station names, highway/intersection descriptions, city, state and retail price, but no latitude/longitude. The endpoint obtains mapped fuel station coordinates from OpenStreetMap along the requested route and conservatively matches those features to the CSV price records. Do not run the old Census batch workflow as the main coordinate source; Census requires structure-number/street-name addresses that this dataset generally does not provide.
