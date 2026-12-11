from django.urls import path
from .views import MyFacilitiesView, PatientListCreateView, PatientDetailView, AppointmentListCreateView, DashboardView

urlpatterns = [
    path("facilities/", MyFacilitiesView.as_view(), name="my-facilities"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("patients/", PatientListCreateView.as_view(), name="patients"),
    path("patients/<uuid:pk>/", PatientDetailView.as_view(), name="patient-detail"),
    path("appointments/", AppointmentListCreateView.as_view(), name="appointments"),
]
