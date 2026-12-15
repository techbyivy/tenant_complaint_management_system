from django.contrib import admin

# Register your models here.

from django.contrib.auth.admin import UserAdmin
from .models import User

if not admin.site.is_registered(User):
    @admin.register(User)
    class CustomUserAdmin(UserAdmin):
        list_display = ('username', 'email', 'unit', 'role', 'specialty')
        fieldsets = UserAdmin.fieldsets + (('TenantCMS', {'fields': ('role', 'phone', 'unit', 'specialty')}),)
