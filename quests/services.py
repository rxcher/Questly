from collections import Counter, defaultdict
from datetime import timedelta
from typing import Protocol
from uuid import uuid4

from django.core.paginator import Paginator
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException

from .models import Activity, Completion, Quest, Tag, User


class Conflict(APIException):
    status_code = 409


class Levels(Protocol):
    def calculate(self, xp: int) -> dict: ...


class LinearLevels:
    step = 250
    ranks = {1: 'Искатель', 3: 'Странник', 5: 'Рыцарь', 10: 'Хранитель', 15: 'Легенда'}

    def calculate(self, xp):
        completed, current = divmod(xp, self.step)
        level = completed + 1
        return dict(level=level, total=xp, current=current, target=self.step,
                    remaining=self.step-current, rank=self.ranks[max(n for n in self.ranks if n <= level)])


def streak(days, today):
    cursor = today if today in days else today - timedelta(days=1)
    length = 0
    while cursor in days:
        length += 1
        cursor -= timedelta(days=1)
    return length


def longest(days):
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    return best


def calendar_week(totals, today):
    week = []
    for index, label in enumerate('Пн Вт Ср Чт Пт Сб Вс'.split()):
        date = today + timedelta(days=index-today.weekday())
        week.append(dict(label=label, date=date.isoformat(), today=date == today,
                         active=date in totals, xp=totals[date]))
    return week


def achievements(totals, stats, amount):
    return [
        ('trophy', 'Первый шаг', 'Выполнить первый квест', amount, 1),
        ('fire', 'В огне', 'Выполнять квесты 7 дней подряд', longest(totals), 7),
        ('gem', 'Коллекционер', 'Набрать 1 000 XP', stats['total'], 1000),
        ('sword', 'Мастер', 'Выполнить 50 квестов', amount, 50),
        ('bolt', 'На скорости', 'Набрать 150 XP за один день', max(totals.values(), default=0), 150),
        ('crown', 'Легенда', 'Достичь 15 уровня', stats['level'], 15),
    ]


def toggle(quest, done):
    """Caller holds the quest row lock until the transaction commits."""
    today = timezone.localdate()
    item = quest.completions.filter(day=today).first()
    if done:
        if item:
            raise Conflict('Сегодня этот квест уже выполнен.')
        return Completion.objects.create(quest=quest, day=today).xp
    if not item:
        raise Conflict('За сегодня нет отметки для отмены.')
    item.quest = quest
    item.delete()
    return -item.xp


def set_archived(quest, archived):
    if bool(quest.archived_at) == archived:
        raise Conflict('Квест уже в этом состоянии.')
    quest.archived_at = timezone.now() if archived else None
    quest.save(update_fields=['archived_at'])


def quest_data(quest):
    return dict(id=quest.pk, title=quest.title, icon=quest.icon, difficulty=quest.difficulty,
                label=quest.get_difficulty_display(), reward=quest.reward,
                tags=[tag.pk for tag in quest.tags.all()])


class Dashboard:
    def __init__(self, levels: Levels):
        self.levels = levels

    def build(self, user):
        today = timezone.localdate()
        totals = Counter()
        by_quest = defaultdict(dict)
        history = Completion.objects.filter(quest__user=user).values_list('quest_id', 'day', 'xp')
        for quest_id, day, xp in history.iterator():
            by_quest[quest_id][day] = xp
            totals[day] += xp

        quests = []
        active = user.quests.active().prefetch_related('tags').order_by('id')
        for quest in active:
            days = by_quest[quest.pk]
            quests.append(dict(**quest_data(quest), done=today in days, streak=streak(days, today),
                               points=days.get(today, quest.reward)))
        quests.sort(key=lambda q: q['done'])
        count = len(quests)
        completed = sum(q['done'] for q in quests)
        stats = self.levels.calculate(sum(totals.values()))
        stats.update(completed=completed, count=count, percent=round(100*completed/count) if count else 0,
                     streak=streak(totals, today), earned=totals[today])

        week = calendar_week(totals, today)
        stats['weekly'] = sum(d['xp'] for d in week)
        stats['active_days'] = sum(d['active'] for d in week)
        stats['goal'] = user.weekly_goal
        badges = achievements(totals, stats, sum(map(len, by_quest.values())))
        return dict(quests=quests, stats=stats, week=week, badges=badges,
                    tags=list(Tag.objects.values('id', 'name')), day=today.isoformat())


dashboard = Dashboard(LinearLevels())


def journal(user, page, xp_only=False):
    history = user.activities.all()
    if xp_only:
        history = history.exclude(change=0)
    events = Paginator(history, 20).get_page(page)
    archive = user.quests.archived().order_by('-archived_at')
    return events, archive


@transaction.atomic
def demo():
    user = User.objects.create_user(email=f'{uuid4()}@demo.invalid', name='Алексей', demo=True)
    examples = [
        ('Прочитать 20 страниц', 'book', 'medium', 12, 'Учёба', False),
        ('Сделать тренировку', 'dumbbell', 'hard', 9, 'Спорт', False),
        ('Медитация 10 минут', 'lotus', 'easy', 3, 'Отдых', False),
        ('Лечь спать до 23:00', 'moon', 'medium', 4, 'Здоровье', False),
        ('Выпить 2 литра воды', 'water', 'easy', 9, 'Здоровье', True),
        ('Утренняя зарядка', 'bolt', 'medium', 7, 'Спорт', True),
    ]
    tags = {t.name: t for t in Tag.objects.all()}
    now = timezone.now()
    user.activities.update(created_at=now-timedelta(days=14))
    for title, icon, difficulty, length, tag, done in examples:
        start = now-timedelta(days=length, minutes=10)
        q = user.quests.create(title=title, icon=icon, difficulty=difficulty, created_at=start)
        if tag in tags:
            q.tags.add(tags[tag])
        user.activities.filter(action='Квест создан', title=title).update(created_at=start)
        rows = [Completion(quest=q, day=timezone.localdate(now)-timedelta(days=i), xp=q.reward)
                for i in range(length, -1 if done else 0, -1)]
        Completion.objects.bulk_create(rows)
        Activity.objects.bulk_create([
            Activity(user=user, subject=row, action='Квест выполнен', title=title,
                     change=row.xp, created_at=now-timedelta(days=(timezone.localdate(now)-row.day).days))
            for row in rows
        ])
    return user
