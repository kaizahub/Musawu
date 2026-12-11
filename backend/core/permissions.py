from rest_framework.permissions import BasePermission
from .models import Membership

class FacilityAccess(BasePermission):
    """Require an active membership for the selected facility on every request."""
    def has_permission(self, request, view):
        facility_id = request.headers.get("X-Facility-ID")
        if not facility_id:
            return False
        membership = Membership.objects.filter(
            facility_id=facility_id, user=request.user, status=Membership.Status.ACTIVE,
            facility__status="ACTIVE"
        ).select_related("role").first()
        if not membership:
            return False
        request.facility = membership.facility
        request.membership = membership
        required = getattr(view, "required_roles", None)
        return not required or membership.role.code in required
