from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Facility, Role, Permission, RolePermission, Membership, Patient, Department, Appointment

admin.site.register(User, UserAdmin)
for model in [Facility, Role, Permission, RolePermission, Membership, Patient, Department, Appointment]:
    admin.site.register(model)
