from django.http import JsonResponse
from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import FuelStation
from .serializers import RoutePlanInputSerializer
from .services.geocoding import geocode_us_place, GeocodingError
from .services.routing import get_route, RoutingError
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
            start = geocode_us_place(data['start'])
            finish = geocode_us_place(data['finish'])
            route = get_route(start, finish)  # one routing API call
            station_qs = FuelStation.objects.filter(latitude__isnull=False, longitude__isnull=False)
            if not station_qs.exists() and route['distance_miles'] > data['max_range_miles']:
                return Response({'error': 'Fuel-price records are imported, but station coordinates have not been enriched yet.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            stations = list(station_qs.values(
                'opis_id', 'source_row', 'name', 'address', 'city', 'state',
                'retail_price', 'latitude', 'longitude'))
            candidates = station_positions(route['geometry'], stations, data['corridor_miles'], route['distance_miles'])
            result = optimize_fuel_stops(route['distance_miles'], candidates, data['max_range_miles'], data['mpg'])
        except GeocodingError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except RoutingError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        return Response({
            'start': {'query': data['start'], **start},
            'finish': {'query': data['finish'], **finish},
            'route': {
                'distance_miles': round(route['distance_miles'], 2),
                'duration_minutes': round(route['duration_seconds'] / 60, 1),
                'geometry': route['geometry'],
            },
            'vehicle': {'max_range_miles': data['max_range_miles'], 'mpg': data['mpg']},
            'fuel': result,
            'fuel_stations_considered': len(candidates),
            'station_data_coverage': {
                'geocoded_stations_in_database': station_qs.count(),
                'total_imported_stations': FuelStation.objects.count(),
                'stations_with_coordinates_on_route_corridor': len(candidates),
            },
            'optimization': {
                'strategy': 'next-cheaper-station greedy strategy',
                'starting_tank': 'assumed full',
                'starting_tank_fuel_cost_included': False,
            },
            'map': {'provider': 'OpenStreetMap', 'attribution': '© OpenStreetMap contributors'},
        })
