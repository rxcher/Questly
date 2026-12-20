from django.db.models.signals import post_delete, post_save, pre_save

from .models import Completion, Quest, User
from .observers import CompletionObserver, QuestObserver, UserObserver

# Модуль загружается один раз в QuestsConfig.ready().
users = UserObserver()
quests = QuestObserver()
completions = CompletionObserver()

post_save.connect(users.saved, sender=User)
post_save.connect(quests.saved, sender=Quest)
pre_save.connect(completions.before_save, sender=Completion)
post_save.connect(completions.saved, sender=Completion)
post_delete.connect(completions.deleted, sender=Completion)
