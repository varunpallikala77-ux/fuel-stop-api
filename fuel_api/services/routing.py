# fuel_api/services/routing.py
#
# Uses:
#   - Nominatim (OpenStreetMap) for geocoding  — free, no key needed
#   - OSRM public server for routing           — free, no key needed

import requests
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

# ── Free public API endpoints ─────────────────────────────────
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL      = "https://router.project-osrm.org/route/v1/driving"

# Required by Nominatim terms of service — identify your app
HEADERS = {
    'User-Agent': 'FuelStopAPI/1.0 (fuel-stop-optimizer)'
}


# ─────────────────────────────────────────────────────────────
# STEP 1: Geocoding — city name → (lat, lon)
# ─────────────────────────────────────────────────────────────

def geocode_location(place_name):
    """
    Converts a city name like "Chicago, IL" into (latitude, longitude).
    Uses OpenStreetMap Nominatim — completely free, no API key needed.
    """
    params = {
        'q'              : place_name + ', USA',
        'format'         : 'json',
        'limit'          : 1,
        'countrycodes'   : 'us',
        'addressdetails' : 1,
    }

    try:
        response = requests.get(
            NOMINATIM_URL,
            params=params,
            headers=HEADERS,
            timeout=10
        )
        response.raise_for_status()
        data = response.json()

        if not data:
            raise ValueError(f"Location not found: '{place_name}'. "
                             f"Try adding state abbreviation e.g. 'Chicago, IL'")

        lat = float(data[0]['lat'])
        lon = float(data[0]['lon'])
        label = data[0].get('display_name', place_name)

        print(f"  📍 Geocoded '{place_name}' → ({lat:.4f}, {lon:.4f})")
        return lat, lon

    except requests.exceptions.Timeout:
        raise ValueError(f"Geocoding timed out for '{place_name}' — try again")
    except requests.exceptions.RequestException as e:
        raise ValueError(f"Geocoding failed: {e}")


# ─────────────────────────────────────────────────────────────
# STEP 2: Routing — get driving route between two points
# ─────────────────────────────────────────────────────────────

def get_driving_route(start_lat, start_lon, end_lat, end_lon):
    """
    Gets a driving route using OSRM (Open Source Routing Machine).
    Completely free public server — no API key needed.

    Returns:
        coordinates    : list of (lat, lon) points along the route
        distance_miles : total trip distance in miles
        duration_hours : estimated driving time in hours
    """

    # OSRM URL format: /route/v1/driving/lon1,lat1;lon2,lat2
    # Note: OSRM wants longitude FIRST, then latitude
    url = f"{OSRM_URL}/{start_lon},{start_lat};{end_lon},{end_lat}"

    params = {
        'overview'    : 'full',       # Get the full detailed route geometry
        'geometries'  : 'geojson',    # Return coordinates in GeoJSON format
        'steps'       : 'false',      # We don't need turn-by-turn directions
    }

    try:
        print(f"  🗺️  Calling OSRM routing API...")
        response = requests.get(
            url,
            params=params,
            headers=HEADERS,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

        if data.get('code') != 'Ok':
            raise ValueError(f"OSRM routing failed: {data.get('message', 'Unknown error')}")

        # Parse coordinates — GeoJSON gives us [longitude, latitude]
        # We flip them to (latitude, longitude)
        raw_coords = data['routes'][0]['geometry']['coordinates']
        coordinates = [(c[1], c[0]) for c in raw_coords]

        # Distance is in meters, duration is in seconds
        distance_meters  = data['routes'][0]['distance']
        duration_seconds = data['routes'][0]['duration']

        distance_miles = distance_meters * 0.000621371
        duration_hours = duration_seconds / 3600

        print(f"  ✅ Route found: {distance_miles:.1f} miles, "
              f"{duration_hours:.1f} hours, "
              f"{len(coordinates)} route points")

        return {
            'coordinates'   : coordinates,
            'distance_miles': round(distance_miles, 2),
            'duration_hours': round(duration_hours, 2),
        }

    except requests.exceptions.Timeout:
        raise ValueError("Routing API timed out — please try again")
    except requests.exceptions.RequestException as e:
        raise ValueError(f"Routing API error: {e}")
    except (KeyError, IndexError) as e:
        raise ValueError(f"Unexpected routing API response: {e}")


# ─────────────────────────────────────────────────────────────
# STEP 3: Main function — geocode both cities then get route
# ─────────────────────────────────────────────────────────────

def get_route_between_cities(start_city, end_city):
    """
    Main function our API view calls.

    Takes two city names → returns full route information.

    Args:
        start_city : e.g. "New York, NY"
        end_city   : e.g. "Los Angeles, CA"

    Returns:
        {
            'start'          : {'name', 'lat', 'lon'},
            'end'            : {'name', 'lat', 'lon'},
            'coordinates'    : [(lat, lon), ...],
            'distance_miles' : 796.8,
            'duration_hours' : 13.8,
        }
    """
    print(f"\n🔍 Getting route: '{start_city}' → '{end_city}'")

    # Geocode start city
    print(f"  Geocoding start location...")
    start_lat, start_lon = geocode_location(start_city)

    # Geocode end city
    print(f"  Geocoding end location...")
    end_lat, end_lon = geocode_location(end_city)

    # Get driving route
    route = get_driving_route(start_lat, start_lon, end_lat, end_lon)

    return {
        'start': {
            'name': start_city,
            'lat' : start_lat,
            'lon' : start_lon,
        },
        'end': {
            'name': end_city,
            'lat' : end_lat,
            'lon' : end_lon,
        },
        'coordinates'   : route['coordinates'],
        'distance_miles': route['distance_miles'],
        'duration_hours': route['duration_hours'],
    }