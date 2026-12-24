from django.urls import path

from trips import views

urlpatterns = [
    path("api/route/", views.route_api),
    path("map/", views.route_map, name="map"),
]
