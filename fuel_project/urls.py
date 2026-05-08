# fuel_project/urls.py
#
# PURPOSE: This is the MASTER URL file.
# All URL files from all apps connect here.
#
# Think of it as the main entrance of a building —
# it directs traffic to the right department.

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),

    # All URLs starting with 'api/' go to fuel_api/urls.py
    path('api/', include('fuel_api.urls')),
]