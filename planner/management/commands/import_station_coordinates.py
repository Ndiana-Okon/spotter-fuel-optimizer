import csv
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from planner.models import FuelStation

class Command(BaseCommand):
    help = "Import reviewed station coordinates from a Census or approved geocoder export."
    def add_arguments(self, parser):
        parser.add_argument("--file", required=True, help="CSV with source_row, latitude, longitude columns")
        parser.add_argument("--include-non-exact", action="store_true", help="Import Census non-exact matches too")
    def handle(self, *args, **opts):
        path = Path(opts["file"])
        if not path.exists():
            raise CommandError(f"Coordinate file not found: {path}")
        updated = skipped = no_match = needs_review = 0
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            required = {"source_row","latitude","longitude"}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError("Required columns: source_row, latitude, longitude")
            for row in reader:
                try:
                    source_row = int(row["source_row"])
                except (TypeError, ValueError):
                    skipped += 1
                    continue
                match_type = (row.get("match_type") or "approved_external").strip()
                match_status = (row.get("match_status") or "Match").strip().lower()
                if match_status not in {"match", "matched"}:
                    FuelStation.objects.filter(source_row=source_row).update(geocode_status="no_match")
                    no_match += 1
                    continue
                if match_type.lower() not in {"exact", "approved_external"} and not opts["include_non_exact"]:
                    FuelStation.objects.filter(source_row=source_row).update(geocode_status="needs_review")
                    needs_review += 1
                    skipped += 1
                    continue
                try:
                    lat, lon = float(row["latitude"]), float(row["longitude"])
                    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                        raise ValueError
                except (TypeError, ValueError):
                    skipped += 1
                    continue
                count = FuelStation.objects.filter(source_row=source_row).update(latitude=lat, longitude=lon,
                    geocode_status="matched_exact" if match_type.lower() == "exact" else "matched_reviewed")
                updated += count
        self.stdout.write(self.style.SUCCESS(f"Updated {updated:,} station rows; marked {no_match:,} no-match rows and {needs_review:,} non-exact rows for review; skipped {skipped:,} invalid rows."))
