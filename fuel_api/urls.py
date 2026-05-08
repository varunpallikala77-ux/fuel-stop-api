# fuel_api/urls.py
#
# PURPOSE: Maps URL paths to views.
#
# Think of it like a RECEPTION DESK:
# "Anyone who asks for /api/fuel-stops/ → send them to FuelStopAPIView"

from django.urls import path
from fuel_api.views import FuelStopAPIView

urlpatterns = [
    path('fuel-stops/', FuelStopAPIView.as_view(), name='fuel-stops'),
]