from datetime import timedelta

from django.utils import timezone

from .models import User


class LastSeenMiddleware:
    """Обновляет время активности не чаще раза в пять минут на игрока."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = request.user
        if response.status_code < 400 and user.is_authenticated and not user.demo:
            now = timezone.now()
            if not user.last_seen or now - user.last_seen >= timedelta(minutes=5):
                User.objects.filter(pk=user.pk).update(last_seen=now)
        return response
