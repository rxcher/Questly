from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import BasePermission


class BearerToken(TokenAuthentication):
    keyword = 'Bearer'


class QuestPolicy(BasePermission):
    """На сайте и в API конкретным квестом управляет только его владелец."""

    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.pk


class Gate:
    @staticmethod
    def can_export(user):
        return user.is_authenticated and user.is_active and not user.demo
