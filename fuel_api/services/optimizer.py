# fuel_api/services/optimizer.py
import math
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def haversine_miles(lat1, lon1, lat2, lon2):
    R = 3958.8
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def sample_route_points(coordinates, interval_miles=20):
    if not coordinates:
        return []

    sampled = [(coordinates[0][0], coordinates[0][1], 0.0)]
    cumulative_miles = 0.0
    miles_since_last_sample = 0.0

    for i in range(1, len(coordinates)):
        lat1, lon1 = coordinates[i-1]
        lat2, lon2 = coordinates[i]
        segment = haversine_miles(lat1, lon1, lat2, lon2)
        cumulative_miles += segment
        miles_since_last_sample += segment

        if miles_since_last_sample >= interval_miles:
            sampled.append((lat2, lon2, cumulative_miles))
            miles_since_last_sample = 0.0

    last = coordinates[-1]
    sampled.append((last[0], last[1], cumulative_miles))
    return sampled


def find_optimal_fuel_stops(route_data, fuel_service):
    """
    Core algorithm:
    - Start with full tank = 500 miles range
    - Drive along route subtracting miles
    - ONLY stop when tank hits 50 miles remaining (threshold)
    - OR when remaining range < miles left to destination
      but ONLY if destination is within one tank away (≤ 500 miles)
    - Fill up completely at the cheapest nearby station
    - Repeat until destination reached
    """

    vehicle_range = settings.VEHICLE_RANGE_MILES          # 500
    mpg           = settings.VEHICLE_MPG                  # 10
    threshold     = settings.FUEL_SEARCH_THRESHOLD_MILES  # 50

    total_distance = route_data['distance_miles']
    coordinates    = route_data['coordinates']

    print(f"\n⛽ Optimizing fuel stops for {total_distance:.1f} mile trip...")
    print(f"   Range: {vehicle_range} miles | MPG: {mpg} | Stop at: {threshold} miles left")

    sampled_points = sample_route_points(coordinates, interval_miles=20)
    print(f"   Checking {len(sampled_points)} points along route")

    fuel_stops      = []
    remaining_range = float(vehicle_range)  # Start completely full

    for i in range(1, len(sampled_points)):
        lat, lon, cum_miles  = sampled_points[i]
        prev_miles           = sampled_points[i-1][2]

        # Burn fuel for this segment
        segment              = cum_miles - prev_miles
        remaining_range     -= segment
        miles_to_destination = total_distance - cum_miles

        # ── Stop conditions ────────────────────────────────────
        #
        # Condition 1: Tank nearly empty (≤ 50 miles remaining)
        tank_nearly_empty = remaining_range <= threshold

        # Condition 2: Cannot reach destination on current fuel
        # BUT only relevant when destination is within one full tank
        # (if dest is 700 miles away and we have 480 range, we KNOW
        #  we'll need to stop later — don't stop now, wait for condition 1)
        cant_reach_dest = (
            remaining_range < miles_to_destination and
            miles_to_destination <= vehicle_range
        )

        # Never stop if we're almost at the destination
        almost_there = miles_to_destination <= 10

        needs_fuel = (tank_nearly_empty or cant_reach_dest) and not almost_there

        if needs_fuel:
            miles_used     = vehicle_range - remaining_range
            gallons_needed = round(miles_used / mpg, 2)

            print(f"\n   🔍 Stop needed at mile {cum_miles:.0f} "
                  f"(range left: {remaining_range:.0f} mi, "
                  f"dest: {miles_to_destination:.0f} mi away)")

            # Find cheapest station — try 50 miles first, then 100
            station = fuel_service.find_cheapest_station_near_point(
                lat, lon, radius_miles=50
            )
            if not station:
                print(f"   ⚠️  Expanding search to 100 miles...")
                station = fuel_service.find_cheapest_station_near_point(
                    lat, lon, radius_miles=100
                )

            if station:
                fuel_cost = round(gallons_needed * station['retail_price'], 2)

                fuel_stops.append({
                    'stop_number'     : len(fuel_stops) + 1,
                    'mile_marker'     : round(cum_miles, 1),
                    'station_name'    : station['name'],
                    'address'         : station['address'],
                    'city'            : station['city'],
                    'state'           : station['state'],
                    'price_per_gallon': station['retail_price'],
                    'gallons_added'   : gallons_needed,
                    'fuel_cost'       : fuel_cost,
                    'latitude'        : station['latitude'],
                    'longitude'       : station['longitude'],
                })

                print(f"   ⛽ STOP {len(fuel_stops)}: "
                      f"{station['name']}, {station['city']}, {station['state']} "
                      f"@ ${station['retail_price']}/gal | "
                      f"{gallons_needed} gal | ${fuel_cost}")

                # Reset to full tank
                remaining_range = float(vehicle_range)
            else:
                print(f"   ❌ No station found within 100 miles!")

    total_cost    = round(sum(s['fuel_cost']     for s in fuel_stops), 2)
    total_gallons = round(sum(s['gallons_added'] for s in fuel_stops), 2)
    avg_price     = round(total_cost / total_gallons, 3) if total_gallons > 0 else 0

    print(f"\n✅ {len(fuel_stops)} stops | {total_gallons} gal | ${total_cost} total")

    return {
        'route': {
            'start'               : route_data['start'],
            'end'                 : route_data['end'],
            'total_distance_miles': total_distance,
            'total_duration_hours': route_data['duration_hours'],
        },
        'fuel_stops': fuel_stops,
        'summary': {
            'total_stops'             : len(fuel_stops),
            'total_gallons'           : total_gallons,
            'total_fuel_cost_usd'     : total_cost,
            'average_price_per_gallon': avg_price,
            'vehicle_range_miles'     : vehicle_range,
            'vehicle_mpg'             : mpg,
        }
    }