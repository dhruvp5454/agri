from django.urls import path

from weather.views import (
    WeatherAlertListView,
    WeatherAlertMarkReadView,
    WeatherCurrentView,
    WeatherForecastView,
)

urlpatterns = [
    path("weather/current/", WeatherCurrentView.as_view(), name="weather-current"),
    path("weather/forecast/", WeatherForecastView.as_view(), name="weather-forecast"),
    path("weather/alerts/", WeatherAlertListView.as_view(), name="weather-alert-list"),
    path("weather/alerts/<int:pk>/read/", WeatherAlertMarkReadView.as_view(), name="weather-alert-read"),
]
