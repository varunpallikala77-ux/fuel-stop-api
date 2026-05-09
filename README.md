# Fuel Stop Optimizer API

A Django REST API that calculates the optimal fuel stops for a road trip across the USA.
Given a start and destination city, it finds the cheapest fuel stations along the driving
route and returns the total fuel cost for the trip.

---

## What It Does

- Takes a start and destination city anywhere in the USA
- Finds the driving route using the free OSRM routing API
- Locates the cheapest fuel stations along the route
- Assumes vehicle range of 500 miles and 10 miles per gallon
- Returns all fuel stops with prices and total trip fuel cost

---

## Tech Stack

| Technology | Purpose |
|---|---|
| Django 6.0.5 | Web framework |
| Django REST Framework | API layer |
| OSRM (free) | Driving route API |
| OpenStreetMap Nominatim | Geocoding city to coordinates |
| pandas | CSV data processing |
| scipy KDTree | Fast spatial search for nearby stations |
| pgeocode | US city coordinates database |

---

## How It Works

```text
1. User sends POST request with start and end city
2. API geocodes both cities to GPS coordinates
3. ONE call to OSRM gets the full driving route
4. Route is sampled every 20 miles
5. When fuel drops to 50 miles remaining → find cheapest nearby station
6. KDTree searches 7500+ stations in milliseconds
7. Returns complete trip plan with stops and total cost
```

---

## Performance Design

- Fuel station data loads ONCE at server startup not on every request
- KDTree spatial index enables near instant station lookup
- Only ONE external API call per request which is the routing call
- 7524 fuel stations indexed and searchable in memory

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/varunpallikala77-ux/fuel-stop-api.git
cd fuel-stop-api
```

### 2. Create virtual environment

```bash
python -m venv venv
```

Windows:
```bash
venv\Scripts\activate
```

Mac or Linux:
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install django djangorestframework requests python-dotenv pandas numpy scipy pgeocode
```

### 4. Add the fuel prices CSV

Place the file fuelpricesforbeassessment.csv inside the data folder:

```text
fuel-stop-api/
└── data/
    └── fuelpricesforbeassessment.csv
```

### 5. Run the server

```bash
python manage.py migrate
python manage.py runserver
```

You should see this in the terminal:

```text
✅ Loaded 8151 fuel stations from CSV
✅ Loaded coordinates for 29547 US cities via pgeocode
✅ Matched coordinates: 7524/8151 stations
✅ KDTree built with 7524 stations
🚀 Fuel service ready! 7524 stations indexed.
Starting development server at http://127.0.0.1:8000/
```

---

## API Usage

### Endpoint

```text
POST http://127.0.0.1:8000/api/fuel-stops/
```

### Request Body

```json
{
    "start": "New York, NY",
    "end": "Los Angeles, CA"
}
```

### Example Response

```json
{
    "success": true,
    "route": {
        "start": {
            "name": "New York, NY",
            "lat": 40.7127,
            "lon": -74.006
        },
        "end": {
            "name": "Los Angeles, CA",
            "lat": 34.0537,
            "lon": -118.2428
        },
        "total_distance_miles": 2793.56,
        "total_duration_hours": 49.87
    },
    "fuel_stops": [
        {
            "stop_number": 1,
            "mile_marker": 466.6,
            "station_name": "ERNIES TRUCK PLAZA",
            "address": "I-15, EXIT 112",
            "city": "Beaver",
            "state": "UT",
            "price_per_gallon": 3.399,
            "gallons_added": 46.66,
            "fuel_cost": 158.6,
            "latitude": 38.2807,
            "longitude": -112.6299
        }
    ],
    "summary": {
        "total_stops": 6,
        "total_gallons": 276.04,
        "total_fuel_cost_usd": 872.73,
        "average_price_per_gallon": 3.162,
        "vehicle_range_miles": 500,
        "vehicle_mpg": 10
    }
}
```

---

## Error Handling

### Same city for start and end

```json
{
    "success": false,
    "errors": {
        "non_field_errors": [
            "Start and destination cannot be the same city."
        ]
    }
}
```

### City not found

```json
{
    "success": false,
    "error": "Location not found: InvalidCity",
    "hint": "Make sure city names are valid US locations, e.g. Chicago, IL"
}
```

---

## Project Structure

```text
fuel-stop-api/
│
├── data/
│   └── fuelpricesforbeassessment.csv
│
├── fuel_api/
│   ├── services/
│   │   ├── fuel_data.py
│   │   ├── routing.py
│   │   └── optimizer.py
│   ├── views.py
│   ├── serializers.py
│   ├── urls.py
│   └── apps.py
│
├── fuel_project/
│   ├── settings.py
│   └── urls.py
│
├── manage.py
├── .gitignore
└── README.md
```

---

## Project Structure Explained

| File | Purpose |
|---|---|
| fuel_data.py | Loads 8151 stations from CSV and builds KDTree spatial index at startup |
| routing.py | Makes one call to OSRM to get the full driving route as GPS coordinates |
| optimizer.py | Walks the route every 20 miles and finds cheapest station when fuel is low |
| views.py | Receives the API request, runs the pipeline, returns JSON response |
| serializers.py | Validates input and formats the output cleanly |
| apps.py | Triggers data loading once when Django server starts |

---

## Vehicle Assumptions

| Setting | Value |
|---|---|
| Maximum range | 500 miles |
| Fuel efficiency | 10 miles per gallon |
| Tank capacity | 50 gallons |
| Refuel trigger | When 50 miles of range remain |

---

## Free APIs Used

| API | Purpose | Cost |
|---|---|---|
| OSRM | Driving route calculation | Free, no API key needed |
| OpenStreetMap Nominatim | City name to GPS coordinates | Free, no API key needed |

No API keys are required to run this project.

---

## Author

Varun Pallikala

GitHub: https://github.com/varunpallikala77-ux