from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class AccountManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        user = self.model(email=email.strip().lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra):
        return self.create_user(email, password, is_superuser=True, is_staff=True, **extra)


class User(AbstractUser):
    username = first_name = last_name = None
    email = models.EmailField('Почта', unique=True)
    name = models.CharField('Имя', max_length=32)
    demo = models.BooleanField('Демопрофиль', default=False)
    last_seen = models.DateTimeField('Последняя активность', null=True, editable=False)
    weekly_goal = models.PositiveSmallIntegerField(
        'Цель на неделю (дней с квестами)', default=5,
        validators=[MinValueValidator(1), MaxValueValidator(7)],
    )
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']
    objects = AccountManager()

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def get_full_name(self):
        return self.name

    get_short_name = get_full_name

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(weekly_goal__range=(1, 7)), name='goal_1_to_7')
        ]
        verbose_name = 'пользователь'
        verbose_name_plural = 'Пользователи'


class Tag(models.Model):
    name = models.CharField('Название', max_length=45, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['pk']
        verbose_name = 'тег'
        verbose_name_plural = 'Теги'


class QuestQuerySet(models.QuerySet):
    def active(self):
        return self.filter(archived_at__isnull=True)

    def archived(self):
        return self.filter(archived_at__isnull=False)


class Quest(models.Model):
    objects = QuestQuerySet.as_manager()
    ICONS = {'book': 'Книга', 'dumbbell': 'Гантель', 'water': 'Вода', 'lotus': 'Лотос',
             'bolt': 'Молния', 'moon': 'Луна', 'heart': 'Сердце', 'sword': 'Меч',
             'leaf': 'Лист', 'gem': 'Кристалл'}
    DIFFICULTIES = {'easy': 'Лёгкий', 'medium': 'Средний', 'hard': 'Сложный'}
    REWARDS = {'easy': 10, 'medium': 25, 'hard': 50}
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='quests', verbose_name='Игрок')
    title = models.CharField('Название', max_length=80)
    icon = models.CharField('Значок', max_length=24, choices=ICONS)
    difficulty = models.CharField('Сложность', max_length=10, choices=DIFFICULTIES)
    tags = models.ManyToManyField(Tag, related_name='quests', blank=True, verbose_name='Теги')
    archived_at = models.DateTimeField('В архиве с', null=True, blank=True)
    created_at = models.DateTimeField('Создан', default=timezone.now)

    @property
    def reward(self):
        return self.REWARDS[self.difficulty]

    def save(self, *args, **kwargs):
        self.title = ' '.join(self.title.split())
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = 'квест'
        verbose_name_plural = 'Квесты'


class Completion(models.Model):
    quest = models.ForeignKey(Quest, on_delete=models.CASCADE, related_name='completions', verbose_name='Квест')
    day = models.DateField('День', default=timezone.localdate)
    xp = models.PositiveSmallIntegerField('Опыт', editable=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['quest', 'day'], name='daily_quest_once')]
        verbose_name = 'выполнение'
        verbose_name_plural = 'Выполнения'


class Activity(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activities', verbose_name='Игрок')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    subject = GenericForeignKey()
    action = models.CharField('Событие', max_length=60)
    title = models.CharField('Название', max_length=100)
    change = models.SmallIntegerField('Изменение XP', default=0)
    created_at = models.DateTimeField('Время', default=timezone.now)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['user', '-created_at'])]
        verbose_name = 'событие'
        verbose_name_plural = 'Журнал'
