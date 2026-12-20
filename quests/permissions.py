from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import BasePermission


class BearerToken(TokenAuthentication):
    keyword = 'Bearer'


class OwnerOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.pk
