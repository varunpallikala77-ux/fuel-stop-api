# fuel_api/serializers.py
#
# PURPOSE: Serializers do TWO things:
#   1. VALIDATE incoming data (check that "start" and "end" are provided)
#   2. FORMAT outgoing data (structure our response nicely)
#
# Think of a serializer as a FORM VALIDATOR —
# it checks the user filled in all required fields correctly
# before we do any real work.

from rest_framework import serializers


# ── Input Serializer ─────────────────────────────────────────
# This validates what the USER SENDS TO US

class RouteRequestSerializer(serializers.Serializer):
    """
    Validates the incoming API request.
    The user must send exactly these two fields.
    """
    start = serializers.CharField(
        max_length=200,
        help_text="Starting city, e.g. 'New York, NY'"
    )
    end = serializers.CharField(
        max_length=200,
        help_text="Destination city, e.g. 'Los Angeles, CA'"
    )

    def validate_start(self, value):
        """Clean up the start value — strip extra spaces."""
        return value.strip()

    def validate_end(self, value):
        """Clean up the end value — strip extra spaces."""
        return value.strip()

    def validate(self, data):
        """
        Cross-field validation — runs after individual field validation.
        Make sure start and end are not the same city.
        """
        if data['start'].lower() == data['end'].lower():
            raise serializers.ValidationError(
                "Start and destination cannot be the same city."
            )
        return data


# ── Output Serializers ───────────────────────────────────────
# These format WHAT WE SEND BACK TO THE USER

class FuelStopSerializer(serializers.Serializer):
    """Formats a single fuel stop."""
    stop_number         = serializers.IntegerField()
    mile_marker         = serializers.FloatField()
    station_name        = serializers.CharField()
    address             = serializers.CharField()
    city                = serializers.CharField()
    state               = serializers.CharField()
    price_per_gallon    = serializers.FloatField()
    gallons_added       = serializers.FloatField()
    fuel_cost           = serializers.FloatField()
    latitude            = serializers.FloatField()
    longitude           = serializers.FloatField()


class RouteInfoSerializer(serializers.Serializer):
    """Formats the route information."""
    start                = serializers.DictField()
    end                  = serializers.DictField()
    total_distance_miles = serializers.FloatField()
    total_duration_hours = serializers.FloatField()


class TripSummarySerializer(serializers.Serializer):
    """Formats the trip cost summary."""
    total_stops              = serializers.IntegerField()
    total_gallons            = serializers.FloatField()
    total_fuel_cost_usd      = serializers.FloatField()
    average_price_per_gallon = serializers.FloatField()
    vehicle_range_miles      = serializers.IntegerField()
    vehicle_mpg              = serializers.IntegerField()