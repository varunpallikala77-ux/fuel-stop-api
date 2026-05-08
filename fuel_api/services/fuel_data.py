# fuel_api/services/fuel_data.py
#
# PURPOSE: This file does ONE job — load the CSV fuel data and make it
#          searchable by location (latitude/longitude) very quickly.
#
# It runs ONCE when Django starts, not on every API call.
# Think of it as "pre-loading" your data into a fast lookup table.

import pandas as pd
import numpy as np
from scipy.spatial import KDTree
from django.conf import settings
import logging

# Logger helps us print messages to the terminal for debugging
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# STEP 1: Load and clean the CSV data
# ─────────────────────────────────────────────────────────────

def load_fuel_data():
    """
    Reads the CSV file and returns a clean pandas DataFrame.
    
    A DataFrame is like an Excel spreadsheet in Python —
    rows and columns you can filter and search easily.
    """
    try:
        df = pd.read_csv(settings.FUEL_CSV_PATH)
        
        # Rename columns to remove spaces (spaces in column names cause bugs)
        df.columns = [col.strip().replace(' ', '_') for col in df.columns]
        
        # At this point our columns are:
        # OPIS_Truckstop_ID, Truckstop_Name, Address, City, State, Rack_ID, Retail_Price
        
        # Remove any rows where price is missing or zero (bad data)
        df = df[df['Retail_Price'] > 0].copy()
        
        # Remove rows with missing names or addresses
        df = df.dropna(subset=['Truckstop_Name', 'City', 'State'])
        
        logger.info(f"✅ Loaded {len(df)} fuel stations from CSV")
        return df
        
    except FileNotFoundError:
        logger.error(f"❌ CSV file not found at: {settings.FUEL_CSV_PATH}")
        raise
    except Exception as e:
        logger.error(f"❌ Error loading fuel CSV: {e}")
        raise


# ─────────────────────────────────────────────────────────────
# STEP 2: Add GPS coordinates using OpenRouteService Geocoding
# ─────────────────────────────────────────────────────────────
# 
# PROBLEM: Our CSV has city+state but NO latitude/longitude!
# We need lat/lon to find which stations are near our route.
#
# SOLUTION: We use a USA cities database (free, no API needed)
# to add approximate coordinates to each station.
# This is called "geocoding" — turning an address into coordinates.

def get_us_cities_coordinates():
    """
    Uses pgeocode to get US city coordinates from ZIP code data.
    This is built-in, offline, reliable — no external URL needed!
    
    pgeocode has a built-in database of all US ZIP codes with
    their city names, states, and GPS coordinates.
    """
    try:
        import pgeocode
        
        # Load the US postal code database (downloads once, cached locally)
        nomi = pgeocode.Nominatim('us')
        
        # Get the full internal dataframe pgeocode uses
        # It has: postal_code, place_name, state_code, latitude, longitude
        raw_df = nomi._data
        
        # Print columns so we can see what's available (for debugging)
        logger.info(f"pgeocode columns: {raw_df.columns.tolist()}")
        
        # Build lookup dictionary: (city_lower, state_upper) → (lat, lon)
        coord_map = {}
        
        for _, row in raw_df.iterrows():
            try:
                city = str(row['place_name']).strip().lower()
                state = str(row['state_code']).strip().upper()
                lat = float(row['latitude'])
                lon = float(row['longitude'])
                
                # Only add if valid coordinates
                if pd.notna(lat) and pd.notna(lon):
                    key = (city, state)
                    # Keep the first match for each city (most populated)
                    if key not in coord_map:
                        coord_map[key] = (lat, lon)
            except (ValueError, KeyError):
                continue
        
        logger.info(f"✅ Loaded coordinates for {len(coord_map)} US cities via pgeocode")
        return coord_map
        
    except Exception as e:
        logger.warning(f"⚠️ pgeocode failed: {e}")
        # Last resort fallback — major US cities hardcoded
        return get_fallback_coordinates()


def get_fallback_coordinates():
    """
    Hardcoded coordinates for the most common US truck stop cities.
    Used only if pgeocode fails completely.
    """
    return {
        ('new york', 'NY'): (40.7128, -74.0060),
        ('los angeles', 'CA'): (34.0522, -118.2437),
        ('chicago', 'IL'): (41.8781, -87.6298),
        ('houston', 'TX'): (29.7604, -95.3698),
        ('phoenix', 'AZ'): (33.4484, -112.0740),
        ('philadelphia', 'PA'): (39.9526, -75.1652),
        ('san antonio', 'TX'): (29.4241, -98.4936),
        ('dallas', 'TX'): (32.7767, -96.7970),
        ('san diego', 'CA'): (32.7157, -117.1611),
        ('jacksonville', 'FL'): (30.3322, -81.6557),
        ('austin', 'TX'): (30.2672, -97.7431),
        ('fort worth', 'TX'): (32.7555, -97.3308),
        ('columbus', 'OH'): (39.9612, -82.9988),
        ('charlotte', 'NC'): (35.2271, -80.8431),
        ('indianapolis', 'IN'): (39.7684, -86.1581),
        ('san francisco', 'CA'): (37.7749, -122.4194),
        ('seattle', 'WA'): (47.6062, -122.3321),
        ('denver', 'CO'): (39.7392, -104.9903),
        ('nashville', 'TN'): (36.1627, -86.7816),
        ('oklahoma city', 'OK'): (35.4676, -97.5164),
        ('atlanta', 'GA'): (33.7490, -84.3880),
        ('miami', 'FL'): (25.7617, -80.1918),
        ('minneapolis', 'MN'): (44.9778, -93.2650),
        ('kansas city', 'MO'): (39.0997, -94.5786),
        ('memphis', 'TN'): (35.1495, -90.0490),
        ('st. louis', 'MO'): (38.6270, -90.1994),
        ('st louis', 'MO'): (38.6270, -90.1994),
        ('louisville', 'KY'): (38.2527, -85.7585),
        ('baltimore', 'MD'): (39.2904, -76.6122),
        ('milwaukee', 'WI'): (43.0389, -87.9065),
        ('albuquerque', 'NM'): (35.0844, -106.6504),
        ('tucson', 'AZ'): (32.2226, -110.9747),
        ('fresno', 'CA'): (36.7378, -119.7871),
        ('sacramento', 'CA'): (38.5816, -121.4944),
        ('mesa', 'AZ'): (33.4152, -111.8315),
        ('omaha', 'NE'): (41.2565, -95.9345),
        ('cleveland', 'OH'): (41.4993, -81.6944),
        ('raleigh', 'NC'): (35.7796, -78.6382),
        ('virginia beach', 'VA'): (36.8529, -75.9780),
        ('colorado springs', 'CO'): (38.8339, -104.8214),
        ('el paso', 'TX'): (31.7619, -106.4850),
        ('portland', 'OR'): (45.5051, -122.6750),
        ('las vegas', 'NV'): (36.1699, -115.1398),
        ('detroit', 'MI'): (42.3314, -83.0458),
        ('boston', 'MA'): (42.3601, -71.0589),
        ('salt lake city', 'UT'): (40.7608, -111.8910),
        ('birmingham', 'AL'): (33.5186, -86.8104),
        ('jackson', 'MS'): (32.2988, -90.1848),
        ('little rock', 'AR'): (34.7465, -92.2896),
        ('des moines', 'IA'): (41.5868, -93.6250),
        ('baton rouge', 'LA'): (30.4515, -91.1871),
        ('new orleans', 'LA'): (29.9511, -90.0715),
        ('richmond', 'VA'): (37.5407, -77.4360),
        ('cincinnati', 'OH'): (39.1031, -84.5120),
        ('pittsburgh', 'PA'): (40.4406, -79.9959),
        ('greensboro', 'NC'): (36.0726, -79.7920),
        ('buffalo', 'NY'): (42.8864, -78.8784),
        ('lincoln', 'NE'): (40.8136, -96.7026),
        ('fort wayne', 'IN'): (41.0793, -85.1394),
        ('madison', 'WI'): (43.0731, -89.4012),
        ('lubbock', 'TX'): (33.5779, -101.8552),
        ('chandler', 'AZ'): (33.3062, -111.8413),
        ('laredo', 'TX'): (27.5306, -99.4803),
        ('norfolk', 'VA'): (36.8508, -76.2859),
        ('spokane', 'WA'): (47.6588, -117.4260),
        ('henderson', 'NV'): (36.0395, -114.9817),
        ('reno', 'NV'): (39.5296, -119.8138),
        ('boise', 'ID'): (43.6150, -116.2023),
        ('garland', 'TX'): (32.9126, -96.6389),
        ('irving', 'TX'): (32.8140, -96.9489),
        ('scottsdale', 'AZ'): (33.4942, -111.9261),
        ('fremont', 'CA'): (37.5485, -121.9886),
        ('glendale', 'AZ'): (33.5387, -112.1860),
        ('hialeah', 'FL'): (25.8576, -80.2781),
        ('montgomery', 'AL'): (32.3617, -86.2792),
        ('shreveport', 'LA'): (32.5252, -93.7502),
        ('akron', 'OH'): (41.0814, -81.5190),
        ('knoxville', 'TN'): (35.9606, -83.9207),
        ('glendale', 'CA'): (34.1425, -118.2551),
        ('tallahassee', 'FL'): (30.4518, -84.2807),
        ('worcester', 'MA'): (42.2626, -71.8023),
        ('aurora', 'CO'): (39.7294, -104.8319),
        ('elk grove', 'CA'): (38.4088, -121.3716),
        ('mobile', 'AL'): (30.6954, -88.0399),
        ('amarillo', 'TX'): (35.2220, -101.8313),
        ('springfield', 'MO'): (37.2090, -93.2923),
        ('springfield', 'IL'): (39.7817, -89.6501),
        ('wichita', 'KS'): (37.6872, -97.3301),
        ('topeka', 'KS'): (39.0489, -95.6780),
        ('fargo', 'ND'): (46.8772, -96.7898),
        ('sioux falls', 'SD'): (43.5446, -96.7311),
        ('providence', 'RI'): (41.8240, -71.4128),
        ('hartford', 'CT'): (41.7658, -72.6851),
        ('columbia', 'SC'): (34.0007, -81.0348),
        ('charleston', 'SC'): (32.7765, -79.9311),
        ('savannah', 'GA'): (32.0835, -81.0998),
        ('gainesville', 'FL'): (29.6516, -82.3248),
        ('orlando', 'FL'): (28.5383, -81.3792),
        ('tampa', 'FL'): (27.9506, -82.4572),
        ('st. petersburg', 'FL'): (27.7676, -82.6403),
        ('st petersburg', 'FL'): (27.7676, -82.6403),
    }


def add_coordinates_to_stations(df, coord_map):
    """
    Matches each fuel station's City+State to its GPS coordinates.
    Stations that can't be matched are dropped.
    """
    lats = []
    lons = []
    
    for _, row in df.iterrows():
        city = str(row['City']).strip().lower()
        state = str(row['State']).strip().upper()
        key = (city, state)
        
        if key in coord_map:
            lat, lon = coord_map[key]
            lats.append(lat)
            lons.append(lon)
        else:
            lats.append(None)
            lons.append(None)
    
    df = df.copy()
    df['latitude'] = lats
    df['longitude'] = lons
    
    # Drop stations we couldn't find coordinates for
    before = len(df)
    df = df.dropna(subset=['latitude', 'longitude'])
    after = len(df)
    
    logger.info(f"✅ Matched coordinates: {after}/{before} stations")
    return df


# ─────────────────────────────────────────────────────────────
# STEP 3: Build the KDTree spatial index
# ─────────────────────────────────────────────────────────────

def build_spatial_index(df):
    """
    Builds a KDTree from all station coordinates.
    
    KDTree explanation:
    - Takes all (lat, lon) points
    - Organizes them in a tree structure
    - Later, we can ask: "give me all points within X distance of (lat, lon)"
    - This is MUCH faster than checking every single station
    
    We convert degrees to radians because KDTree works with 
    3D coordinates on a sphere (the Earth) for accuracy.
    """
    # Convert lat/lon to radians for spherical distance calculation
    coords_rad = np.radians(df[['latitude', 'longitude']].values)
    
    # Build the tree
    tree = KDTree(coords_rad)
    
    logger.info(f"✅ KDTree built with {len(df)} stations")
    return tree


# ─────────────────────────────────────────────────────────────
# STEP 4: The FuelDataService class — combines everything
# ─────────────────────────────────────────────────────────────

class FuelDataService:
    """
    This class holds all our fuel station data and the KDTree.
    
    It's initialized ONCE when Django starts (see apps.py later).
    After that, any part of our code can use it instantly.
    
    Think of it as a "singleton" — one shared instance for the whole app.
    """
    
    def __init__(self):
        self.df = None          # The fuel stations DataFrame
        self.tree = None        # The KDTree for fast spatial search
        self.is_ready = False   # Flag: is data loaded yet?
    
    def initialize(self):
        """Load everything. Called once at startup."""
        print("  → Loading CSV file...")
        df = load_fuel_data()
        print(f"  → CSV loaded: {len(df)} stations")

        print("  → Loading city coordinates...")
        coord_map = get_us_cities_coordinates()
        print(f"  → Cities loaded: {len(coord_map)} cities")

        print("  → Matching stations to coordinates...")
        df = add_coordinates_to_stations(df, coord_map)
        print(f"  → Matched: {len(df)} stations have coordinates")

        print("  → Building KDTree spatial index...")
        self.tree = build_spatial_index(df)
        self.df = df.reset_index(drop=True)
        self.is_ready = True
        print(f"  → KDTree ready! {len(self.df)} stations indexed.")
       
    def find_stations_near_point(self, lat, lon, radius_miles=100):
        """
        Find all fuel stations within radius_miles of a given point.
        
        Args:
            lat: latitude of the point (e.g., a point along your route)
            lon: longitude of the point
            radius_miles: search radius in miles
        
        Returns:
            DataFrame of nearby stations, sorted by price (cheapest first)
        """
        if not self.is_ready:
            raise RuntimeError("FuelDataService not initialized yet!")
        
        # Earth's radius in miles
        EARTH_RADIUS_MILES = 3958.8
        
        # Convert our search point to radians
        point_rad = np.radians([lat, lon])
        
        # Convert miles radius to radians (for the KDTree)
        radius_rad = radius_miles / EARTH_RADIUS_MILES
        
        # Query the KDTree — this is the fast part! ⚡
        # Returns indices of all stations within the radius
        indices = self.tree.query_ball_point(point_rad, radius_rad)
        
        if not indices:
            return pd.DataFrame()  # Empty — no stations found nearby
        
        # Get those stations from our DataFrame
        nearby = self.df.iloc[indices].copy()
        
        # Sort by price (cheapest first — we want to save money!)
        nearby = nearby.sort_values('Retail_Price')
        
        return nearby
    
    def find_cheapest_station_near_point(self, lat, lon, radius_miles=100):
        """
        Returns just the single cheapest station near a point.
        Convenience wrapper around find_stations_near_point.
        """
        nearby = self.find_stations_near_point(lat, lon, radius_miles)
        
        if nearby.empty:
            return None
        
        # Return the first row (cheapest) as a dictionary
        station = nearby.iloc[0]
        return {
            'name': station['Truckstop_Name'],
            'address': station['Address'],
            'city': station['City'],
            'state': station['State'],
            'retail_price': round(float(station['Retail_Price']), 3),
            'latitude': float(station['latitude']),
            'longitude': float(station['longitude']),
        }


# ─────────────────────────────────────────────────────────────
# STEP 5: Create the global instance
# ─────────────────────────────────────────────────────────────
# 
# This creates ONE instance that the whole Django app shares.
# It's like creating one shared phone book for the whole office.

fuel_service = FuelDataService()