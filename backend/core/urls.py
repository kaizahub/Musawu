from django.urls import path
from .views import MyFacilitiesView, PatientListCreateView, PatientDetailView, AppointmentListCreateView, DashboardView, EncounterListCreateView, EncounterDetailView, SignEncounterView, PatientAllergyListCreateView, ClinicalObservationListCreateView

urlpatterns = [
    path("facilities/", MyFacilitiesView.as_view(), name="my-facilities"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("patients/", PatientListCreateView.as_view(), name="patients"),
    path("patients/<uuid:pk>/", PatientDetailView.as_view(), name="patient-detail"),
    path("appointments/", AppointmentListCreateView.as_view(), name="appointments"),
    path("clinical/encounters/", EncounterListCreateView.as_view(), name="clinical-encounters"),
    path("clinical/encounters/<uuid:pk>/", EncounterDetailView.as_view(), name="clinical-encounter-detail"),
    path("clinical/encounters/<uuid:pk>/sign/", SignEncounterView.as_view(), name="clinical-encounter-sign"),
    path("clinical/allergies/", PatientAllergyListCreateView.as_view(), name="clinical-allergies"),
    path("clinical/observations/", ClinicalObservationListCreateView.as_view(), name="clinical-observations"),
]
