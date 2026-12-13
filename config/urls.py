from django.contrib import admin
from django.urls import path
from planner.views import RoutePlanView, health, demo

urlpatterns = [
    path('admin/', admin.site.urls),
    path('health/', health, name='health'),
    path('demo/', demo, name='demo'),
    path('api/v1/route-plan/', RoutePlanView.as_view(), name='route-plan'),
]
