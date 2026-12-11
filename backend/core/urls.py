from django.urls import path
from .views import MyFacilitiesView, PatientListCreateView, PatientDetailView, AppointmentListCreateView, DashboardView, EncounterListCreateView, EncounterDetailView, SignEncounterView, PatientAllergyListCreateView, ClinicalObservationListCreateView, LabTestDefinitionListCreateView, LabOrderListCreateView, LabSpecimenListCreateView, ReceiveLabSpecimenView, LabResultListCreateView, VerifyLabResultView, ChartOfAccountListCreateView, AccountingPeriodListCreateView, JournalEntryListCreateView, PostJournalEntryView, TrialBalanceView, IncomeStatementView, CloseAccountingPeriodView, BalanceSheetView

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
    path("laboratory/tests/", LabTestDefinitionListCreateView.as_view(), name="lab-test-catalog"),
    path("laboratory/orders/", LabOrderListCreateView.as_view(), name="lab-orders"),
    path("laboratory/specimens/", LabSpecimenListCreateView.as_view(), name="lab-specimens"),
    path("laboratory/specimens/<uuid:pk>/receive/", ReceiveLabSpecimenView.as_view(), name="lab-specimen-receive"),
    path("laboratory/results/", LabResultListCreateView.as_view(), name="lab-results"),
    path("laboratory/results/<uuid:pk>/verify/", VerifyLabResultView.as_view(), name="lab-result-verify"),
    path("finance/accounts/", ChartOfAccountListCreateView.as_view(), name="chart-of-accounts"),
    path("finance/periods/", AccountingPeriodListCreateView.as_view(), name="accounting-periods"),
    path("finance/periods/<uuid:pk>/close/", CloseAccountingPeriodView.as_view(), name="accounting-period-close"),
    path("finance/journals/", JournalEntryListCreateView.as_view(), name="journal-entries"),
    path("finance/journals/<uuid:pk>/post/", PostJournalEntryView.as_view(), name="journal-post"),
    path("finance/reports/trial-balance/", TrialBalanceView.as_view(), name="trial-balance"),
    path("finance/reports/income-statement/", IncomeStatementView.as_view(), name="income-statement"),
    path("finance/reports/balance-sheet/", BalanceSheetView.as_view(), name="balance-sheet"),
]
