# fuel_api/apps.py
#
# PURPOSE: Django calls ready() once when the server finishes starting.
# We use it to load our fuel data into memory before any request arrives.

from django.apps import AppConfig


class FuelApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'fuel_api'

    def ready(self):
        import sys

        # Only initialize during actual server run, not during migrations
        if 'test' in sys.argv:
            return

        # Use print() so it always shows regardless of logging config
        print("🔄 Loading fuel data into memory...")

        try:
            from fuel_api.services.fuel_data import fuel_service
            fuel_service.initialize()
            print(f"🚀 Fuel service ready! {len(fuel_service.df)} stations indexed.")
        except Exception as e:
            print(f"❌ Fuel service failed: {e}")
            import traceback
            traceback.print_exc()