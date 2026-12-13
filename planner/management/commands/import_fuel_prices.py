import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from planner.models import FuelStation

US_STATE_CODES = {"AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA","KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ","NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT","VA","WA","WV","WI","WY","DC"}

class Command(BaseCommand):
    help = "Import the assessment fuel-price CSV; retain US state records and remove exact duplicates."
    def add_arguments(self, parser):
        parser.add_argument("--file", default="data/fuel-prices-for-be-assessment.csv")
        parser.add_argument("--clear", action="store_true")
    def handle(self, *args, **opts):
        path = Path(opts["file"])
        if not path.exists():
            raise CommandError(f"CSV not found: {path}")
        if opts["clear"]:
            FuelStation.objects.all().delete()
        imported = skipped_duplicate = skipped_non_us = skipped_invalid = 0
        seen_rows = set()
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            required = {"OPIS Truckstop ID","Truckstop Name","Address","City","State","Rack ID","Retail Price"}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError(f"CSV must contain columns: {', '.join(sorted(required))}")
            for row_no, row in enumerate(reader, start=2):
                signature = tuple((row.get(column) or "").strip() for column in reader.fieldnames)
                if signature in seen_rows:
                    skipped_duplicate += 1
                    continue
                seen_rows.add(signature)
                state = (row.get("State") or "").strip().upper()
                if state not in US_STATE_CODES:
                    skipped_non_us += 1
                    continue
                try:
                    price = Decimal((row.get("Retail Price") or "").strip())
                    if price <= 0:
                        raise InvalidOperation
                except (InvalidOperation, AttributeError):
                    skipped_invalid += 1
                    continue
                defaults = {"opis_id": (row.get("OPIS Truckstop ID") or "").strip(),
                    "name": (row.get("Truckstop Name") or "").strip(), "address": (row.get("Address") or "").strip(),
                    "city": (row.get("City") or "").strip(), "state": state,
                    "rack_id": (row.get("Rack ID") or "").strip(), "retail_price": price}
                FuelStation.objects.update_or_create(source_row=row_no, defaults=defaults)
                imported += 1
        self.stdout.write(self.style.SUCCESS(f"Imported/updated {imported:,} US stations; removed {skipped_duplicate:,} exact duplicates; excluded {skipped_non_us:,} non-US rows; skipped {skipped_invalid:,} invalid prices."))
        self.stdout.write("Coordinates are not present in the source CSV. Run geocode_stations_census and review its output before importing coordinates.")
