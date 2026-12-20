from django.apps import AppConfig


class QuestsConfig(AppConfig):
    name = 'quests'
    verbose_name = 'Квесты и игроки'

    def ready(self):
        from . import signals  # noqa: F401
