from django.http import JsonResponse
from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import FuelStation
from .serializers import RoutePlanInputSerializer
from .services.geocoding import geocode_us_place, GeocodingError
from .services.routing import get_route, RoutingError
from .services.overpass import get_route_fuel_pois, OverpassError
from .services.station_matcher import match_osm_pois_to_price_records
from .services.optimizer import station_positions, optimize_fuel_stops


def health(request):
    return JsonResponse({'status': 'ok'})


def demo(request):
    return render(request, 'planner/demo.html')


class RoutePlanView(APIView):
    def post(self, request):
        serializer = RoutePlanInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            # Geocode origin/destination (cached), then make one OSRM route request.
            start = geocode_us_place(data['start'])
            finish = geocode_us_place(data['finish'])
            route = get_route(start, finish)

            # The CSV contains road exits/intersections rather than street numbers.
            # Discover mapped fuel POIs along the route with one cached Overpass query,
            # then attach CSV prices only where station/locality matching is credible.
            osm_pois = get_route_fuel_pois(route['geometry'], data['corridor_miles'])
            price_records = list(FuelStation.objects.values(
                'opis_id', 'source_row', 'name', 'address', 'city', 'state',
                'retail_price'))
            matched_stations, match_stats = match_osm_pois_to_price_records(
                osm_pois, price_records)
            candidates = station_positions(
                route['geometry'], matched_stations, data['corridor_miles'],
                route['distance_miles'])
            result = optimize_fuel_stops(
                route['distance_miles'], candidates,
                data['max_range_miles'], data['mpg'])
        except GeocodingError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except RoutingError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except OverpassError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except ValueError as exc:
            return Response({
                'error': str(exc),
                'station_matching': match_stats if 'match_stats' in locals() else {
                    'osm_fuel_pois_found': 0,
                    'price_matched_stations': 0,
                    'unmatched_or_ambiguous_pois': 0,
                },
            }, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        return Response({
            'start': {'query': data['start'], **start},
            'finish': {'query': data['finish'], **finish},
            'route': {
                'distance_miles': round(route['distance_miles'], 2),
                'duration_minutes': round(route['duration_seconds'] / 60, 1),
                'geometry': route['geometry'],
            },
            'vehicle': {
                'max_range_miles': data['max_range_miles'],
                'mpg': data['mpg'],
            },
            'fuel': result,
            'fuel_stations_considered': len(candidates),
            'station_data_coverage': {
                'total_imported_price_records': FuelStation.objects.count(),
                **match_stats,
                'matched_price_stations_on_route_corridor': len(candidates),
            },
            'optimization': {
                'strategy': 'next-cheaper-station greedy strategy',
                'starting_tank': 'assumed full',
                'starting_tank_fuel_cost_included': False,
                'station_coordinates': 'OpenStreetMap mapped fuel-station coordinates',
                'fuel_prices': 'Matched from the supplied Spotter CSV; ambiguous matches excluded',
            },
            'map': {
                'provider': 'Esri World Street Map',
                'attribution': 'Tiles © Esri and its data providers; fuel-station POI data © OpenStreetMap contributors',
            },
        })
