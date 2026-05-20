"""URL patterns for the Healthcare API endpoints."""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Create a router and register viewsets
router = DefaultRouter()
router.register(r'doctors', views.DoctorViewSet)
router.register(r'hospitals', views.HospitalViewSet)
router.register(r'patients', views.PatientViewSet)
router.register(r'admissions', views.AdmissionViewSet)
router.register(r'insurance', views.InsuranceProviderViewSet)

# Wire up our API using automatic URL routing
urlpatterns = [
    path('', include(router.urls)),
    
    # Custom endpoints can be added here if needed
    path('stats/', views.SystemStatsView.as_view(), name='system-stats'),
    path('health/', views.HealthCheckView.as_view(), name='health-check'),
]

# The API URLs are determined automatically by the router