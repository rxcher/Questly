from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from quests.models import User


class Command(BaseCommand):
    help = 'Очистить демопрофили старше недели'

    def handle(self, **options):
        User.objects.filter(demo=True, date_joined__lt=timezone.now() - timedelta(days=7)).delete()
