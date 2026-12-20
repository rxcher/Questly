from django.db.models.signals import post_save, pre_save, post_delete
from django.dispatch import receiver

from .models import Activity, Completion, Quest, User


@receiver(post_save, sender=User)
def profile_changed(sender, instance, created, update_fields, **kwargs):
    if created:
        Activity.objects.create(user=instance, subject=instance, action='Регистрация', title='Начало приключения')
    elif update_fields and 'weekly_goal' in update_fields:
        Activity.objects.create(user=instance, subject=instance, action='Цель изменена',
                                title=f'Активных дней в неделю — {instance.weekly_goal}')
    elif update_fields and 'name' in update_fields:
        Activity.objects.create(user=instance, subject=instance, action='Профиль изменён', title=instance.name)


@receiver(post_save, sender=Quest)
def quest_changed(sender, instance, created, update_fields, **kwargs):
    if created:
        action = 'Квест создан'
    elif update_fields and 'archived_at' in update_fields:
        action = 'В архиве' if instance.archived_at else 'Квест восстановлен'
    else:
        action = 'Квест изменён'
    Activity.objects.create(user_id=instance.user_id, subject=instance, action=action, title=instance.title)


@receiver(pre_save, sender=Completion)
def snapshot(sender, instance, **kwargs):
    if instance._state.adding:
        instance.xp = instance.quest.reward


@receiver(post_save, sender=Completion)
def completed(sender, instance, created, **kwargs):
    if created:
        Activity.objects.create(user_id=instance.quest.user_id, subject=instance,
                                action='Квест выполнен', title=instance.quest.title, change=instance.xp)


@receiver(post_delete, sender=Completion)
def undone(sender, instance, origin, **kwargs):
    # A cascade during account deletion must not recreate history.
    if isinstance(origin, Completion):
        Activity.objects.create(user_id=instance.quest.user_id, subject=instance,
                                action='Отметка отменена', title=instance.quest.title, change=-instance.xp)
