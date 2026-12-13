import csv
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from planner.models import FuelStation
from planner.services.census_geocoding import submit_census_batch, CensusGeocodingError

class Command(BaseCommand):
    help = "Geocode imported US fuel stations using one US Census batch request."
    def add_arguments(self, parser):
        parser.add_argument("--output", default="data/station_coordinates_census.csv")
        parser.add_argument("--benchmark", default="Public_AR_Current")
        parser.add_argument("--limit", type=int, default=None, help="Optional small test batch.")
    def handle(self, *args, **options):
        queryset = FuelStation.objects.filter(geocode_status="pending").order_by("source_row")
        if options["limit"]:
            queryset = queryset[:options["limit"]]
        stations = list(queryset.values("source_row", "address", "city", "state"))
        if not stations:
            self.stdout.write(self.style.WARNING("No pending US stations to geocode."))
            return
        if len(stations) > 10000:
            raise CommandError("Census batch limit is 10,000 records; split the import into batches.")
        self.stdout.write(f"Submitting {len(stations):,} station addresses in one Census request...")
        try:
            results = submit_census_batch(stations, benchmark=options["benchmark"])
        except CensusGeocodingError as exc:
            raise CommandError(str(exc)) from exc
        output_path = Path(options["output"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["source_row","latitude","longitude","match_status","match_type","matched_address"])
            writer.writeheader()
            for result in results:
                writer.writerow({"source_row": result["source_row"],
                    "latitude": result["latitude"] if result["latitude"] is not None else "",
                    "longitude": result["longitude"] if result["longitude"] is not None else "",
                    "match_status": result["match_status"], "match_type": result["match_type"],
                    "matched_address": result["matched_address"]})
        matched = sum(r["latitude"] is not None for r in results)
        self.stdout.write(self.style.SUCCESS(f"Census returned {matched:,} coordinate matches out of {len(results):,}. Saved full audit output to {output_path}."))
        self.stdout.write("Review non-exact matches and highway/interchange addresses before treating coordinates as verified station entrances.")
