import uuid
from rest_framework.permissions import BasePermission
from .models import Membership, RolePermission

class FacilityAccess(BasePermission):
    """Facility selector is untrusted input; active membership is checked on every request."""
    def has_permission(self, request, view):
        facility_id = request.headers.get("X-Facility-ID")
        if not facility_id:
            return False
        try:
            facility_id = uuid.UUID(facility_id)
        except (ValueError, TypeError, AttributeError):
            return False
        membership = Membership.objects.filter(
            facility_id=facility_id, user=request.user, status=Membership.Status.ACTIVE,
            facility__status="ACTIVE"
        ).select_related("role").first()
        if not membership:
            return False
        request.facility = membership.facility
        request.membership = membership
        role_map = getattr(view, "required_roles_by_method", {})
        required_roles = role_map.get(request.method, getattr(view, "required_roles", None))
        if required_roles and membership.role.code not in required_roles:
            return False
        permission_map = getattr(view, "required_permissions_by_method", {})
        required_permission = permission_map.get(request.method)
        if required_permission:
            return RolePermission.objects.filter(role=membership.role, permission__code=required_permission).exists()
        return True
