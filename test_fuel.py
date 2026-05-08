# test_fuel.py
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fuel_project.settings')
django.setup()

print("=" * 55)
print(" FULL PIPELINE TEST: Route + Fuel Optimization")
print("=" * 55)

from fuel_api.services.routing import get_route_between_cities
from fuel_api.services.optimizer import find_optimal_fuel_stops
from fuel_api.services.fuel_data import fuel_service

# Step 1: Get route
print("\n[1] Getting route...")
route = get_route_between_cities("New York, NY", "Los Angeles, CA")

# Step 2: Optimize fuel stops
print("\n[2] Finding optimal fuel stops...")
result = find_optimal_fuel_stops(route, fuel_service)

# Step 3: Display results
print("\n" + "=" * 55)
print(" TRIP SUMMARY")
print("=" * 55)
print(f"  From  : {result['route']['start']['name']}")
print(f"  To    : {result['route']['end']['name']}")
print(f"  Miles : {result['route']['total_distance_miles']}")
print(f"  Hours : {result['route']['total_duration_hours']}")

print(f"\n  Fuel Stops: {result['summary']['total_stops']}")
print(f"  Total Gallons: {result['summary']['total_gallons']}")
print(f"  Total Cost: ${result['summary']['total_fuel_cost_usd']}")
print(f"  Avg $/gal: ${result['summary']['average_price_per_gallon']}")

print("\n  STOPS:")
for stop in result['fuel_stops']:
    print(f"  [{stop['stop_number']}] Mile {stop['mile_marker']} → "
          f"{stop['station_name']}, {stop['city']}, {stop['state']} "
          f"@ ${stop['price_per_gallon']}/gal = ${stop['fuel_cost']}")