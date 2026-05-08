# fuel_api/views.py
#
# PURPOSE: This is where HTTP requests come in and responses go out.
#
# A "view" in Django = a function/class that:
#   1. Receives an HTTP request
#   2. Does some work
#   3. Returns an HTTP response
#
# Our view does:
#   1. Receives POST request with {start, end}
#   2. Validates the input
#   3. Gets the driving route
#   4. Finds optimal fuel stops
#   5. Returns the full trip plan as JSON

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from fuel_api.serializers import (
    RouteRequestSerializer,
    FuelStopSerializer,
    RouteInfoSerializer,
    TripSummarySerializer,
)
from fuel_api.services.routing import get_route_between_cities
from fuel_api.services.optimizer import find_optimal_fuel_stops
from fuel_api.services.fuel_data import fuel_service

import logging
logger = logging.getLogger(__name__)


class FuelStopAPIView(APIView):
    """
    API endpoint: POST /api/fuel-stops/

    Accepts:
        {
            "start": "New York, NY",
            "end":   "Los Angeles, CA"
        }

    Returns:
        Full trip plan with optimal fuel stops and costs.
    """

    def post(self, request):
        """
        Handles POST requests.
        'request' contains everything the user sent us.
        """

        # ── Step 1: Validate input ────────────────────────────
        # Pass the user's data to our serializer for validation
        serializer = RouteRequestSerializer(data=request.data)

        if not serializer.is_valid():
            # If validation fails, return 400 Bad Request with error details
            return Response(
                {
                    'success': False,
                    'errors': serializer.errors
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get the cleaned, validated data
        start_city = serializer.validated_data['start']
        end_city   = serializer.validated_data['end']

        logger.info(f"📨 API Request: {start_city} → {end_city}")

        # ── Step 2: Check fuel service is ready ───────────────
        if not fuel_service.is_ready:
            return Response(
                {
                    'success': False,
                    'error': 'Fuel data service is not ready. Please try again shortly.'
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        # ── Step 3: Get the driving route ─────────────────────
        try:
            route_data = get_route_between_cities(start_city, end_city)
        except ValueError as e:
            # ValueError means something like "city not found"
            return Response(
                {
                    'success': False,
                    'error': str(e),
                    'hint': 'Make sure city names are valid US locations, e.g. "Chicago, IL"'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.error(f"Routing error: {e}")
            return Response(
                {
                    'success': False,
                    'error': 'Failed to get driving route. Please try again.'
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # ── Step 4: Find optimal fuel stops ───────────────────
        try:
            result = find_optimal_fuel_stops(route_data, fuel_service)
        except Exception as e:
            logger.error(f"Optimizer error: {e}")
            return Response(
                {
                    'success': False,
                    'error': 'Failed to calculate fuel stops. Please try again.'
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # ── Step 5: Build and return the response ─────────────
        response_data = {
            'success': True,
            'route': RouteInfoSerializer(result['route']).data,
            'fuel_stops': FuelStopSerializer(
                result['fuel_stops'], many=True   # many=True means it's a list
            ).data,
            'summary': TripSummarySerializer(result['summary']).data,
        }

        logger.info(
            f"✅ Response ready: {result['summary']['total_stops']} stops, "
            f"${result['summary']['total_fuel_cost_usd']} total cost"
        )

        return Response(response_data, status=status.HTTP_200_OK)


    def get(self, request):
        """
        Handles GET requests — just shows API usage instructions.
        Helpful when someone opens the URL in a browser.
        """
        return Response({
            'message': 'Fuel Stop Optimizer API',
            'usage': {
                'method': 'POST',
                'url': '/api/fuel-stops/',
                'body': {
                    'start': 'Starting city (e.g. "New York, NY")',
                    'end':   'Destination city (e.g. "Los Angeles, CA")'
                }
            },
            'example_request': {
                'start': 'New York, NY',
                'end': 'Los Angeles, CA'
            }
        })