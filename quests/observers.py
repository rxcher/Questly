from .models import Activity, Completion


class UserObserver:
    def saved(self, instance, created, update_fields, **kwargs):
        if created:
            action, title = 'Регистрация', 'Начало приключения'
        elif update_fields and 'weekly_goal' in update_fields:
            action, title = 'Цель изменена', f'Активных дней в неделю — {instance.weekly_goal}'
        elif update_fields and 'name' in update_fields:
            action, title = 'Профиль изменён', instance.name
        else:
            return
        Activity.objects.create(user=instance, subject=instance, action=action, title=title)


class QuestObserver:
    def saved(self, instance, created, update_fields, **kwargs):
        if created:
            action = 'Квест создан'
        elif update_fields and 'archived_at' in update_fields:
            action = 'В архиве' if instance.archived_at else 'Квест восстановлен'
        else:
            action = 'Квест изменён'
        Activity.objects.create(user_id=instance.user_id, subject=instance, action=action,
                                title=instance.title)


class CompletionObserver:
    def before_save(self, instance, **kwargs):
        if instance._state.adding:
            instance.xp = instance.quest.reward

    def saved(self, instance, created, **kwargs):
        if created:
            self.record(instance, 'Квест выполнен', instance.xp)

    def deleted(self, instance, origin, **kwargs):
        # При каскадном удалении аккаунта журнал заново не создаём.
        if isinstance(origin, Completion):
            self.record(instance, 'Отметка отменена', -instance.xp)

    def record(self, item, action, points):
        Activity.objects.create(user_id=item.quest.user_id, subject=item, action=action,
                                title=item.quest.title, change=points)
