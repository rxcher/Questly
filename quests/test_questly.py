from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.db import connection, connections
from django.test import Client
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Activity, Completion, Quest, Tag, User
from .services import LinearLevels, dashboard, demo, longest, streak

DATA = {'title': 'Читать   книгу', 'difficulty': 'hard', 'icon': 'book'}
CREDENTIALS = {'name': 'Анна', 'email': 'anna@example.org', 'password': 'secure-Test-1234'}


@pytest.mark.parametrize('total,level,current', [(0, 1, 0), (249, 1, 249), (250, 2, 0),
                                                (515, 3, 15), (1000, 5, 0), (3510, 15, 10)])
def test_level(total, level, current):
    data = LinearLevels().calculate(total)
    assert (data['level'], data['current'], data['remaining']) == (level, current, 250-current)


def test_streak():
    today = date(2026, 1, 1)
    dates = {today-timedelta(days=n) for n in [1, 2, 4, 5, 6]}
    assert streak(dates, today) == 2
    assert streak(dates, today + timedelta(days=1)) == 0
    assert longest(dates) == 3


@pytest.fixture
def user(db):
    return User.objects.create_user(**CREDENTIALS)


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.mark.django_db
def test_postgres():
    assert connection.vendor == 'postgresql'
    with connection.cursor() as cursor:
        cursor.execute('SHOW server_version_num')
        assert int(cursor.fetchone()[0]) // 10000 == 17


def test_snapshot_and_undo(api, user):
    tags = list(Tag.objects.values_list('id', flat=True)[:2])
    response = api.post('/api/quests', {**DATA, 'tags': tags, 'user_id': 50000}, format='json')
    assert response.status_code == 201
    quest = user.quests.get()
    assert quest.title == 'Читать книгу'
    assert quest.tags.count() == 2
    url = f'/api/quests/{quest.id}'
    assert api.post(url+'/check', {'xp': 500}).json() == {'change': 50}
    assert api.post(url+'/check').status_code == 409
    assert isinstance(Activity.objects.first().subject, Completion)
    assert api.put(url, {**DATA, 'difficulty': 'easy'}, format='json').status_code == 200
    assert quest.tags.count() == 0
    assert api.get('/api/quests').json()['quests'][0]['points'] == 50
    assert api.delete(url+'/check').json()['change'] == -50
    assert api.delete(url+'/check').status_code == 409
    assert Activity.objects.first().change == -50
    assert dashboard.build(user)['stats']['total'] == 0


def test_archive(api, user):
    quest = user.quests.create(**DATA)
    url = f'/api/quests/{quest.pk}'
    api.post(url+'/check')
    assert api.delete(url).status_code == 200
    assert api.get(url).status_code == 404
    assert api.get('/api/quests').json()['stats']['total'] == 50
    assert api.get('/api/feed').json()['archive'][0]['id'] == quest.pk
    assert api.post(url+'/restore').status_code == 200
    assert api.post(url+'/restore').status_code == 409
    assert api.post(url+'/check').status_code == 409


def test_access(api, user):
    other = User.objects.create_user('bob@example.org', name='Борис')
    url = f'/api/quests/{other.quests.create(**DATA).pk}'
    assert api.get('/api/quests').json()['quests'] == []
    assert api.get(url).status_code == 403
    assert api.put(url, DATA).status_code == 403
    assert api.post(url+'/check').status_code == 403
    assert api.delete(url+'/check').status_code == 403
    assert api.delete(url).status_code == 403
    assert api.post(url+'/restore').status_code == 403
    assert len(api.get('/api/feed').json()['events']['data']) == 1


def test_validation(api):
    for change in [{'title': '  '}, {'difficulty': 'other'}, {'icon': '../../'}, {'tags': [-1]}]:
        assert api.post('/api/quests', {**DATA, **change}, format='json').status_code == 422


def test_new_day(api, user):
    quest = user.quests.create(**DATA)
    url = f'/api/quests/{quest.pk}/check'
    api.post(url)
    tomorrow = timezone.localdate()+timedelta(days=1)
    with patch('quests.services.timezone.localdate', return_value=tomorrow):
        assert api.delete(url).status_code == 409
        assert api.post(url).status_code == 200
        stats = dashboard.build(user)['stats']
        assert (stats['streak'], stats['earned'], stats['total']) == (2, 50, 100)


def test_constant_queries(user, django_assert_num_queries):
    for n in [1, 12]:
        for i in range(n):
            quest = user.quests.create(**DATA)
            quest.tags.add(Tag.objects.first())
        with django_assert_num_queries(4):
            data = dashboard.build(user)
        assert data['quests'][0]['tags']


@pytest.mark.django_db
def test_token():
    api = APIClient()
    assert api.get('/api/quests').status_code == 401
    response = api.post('/api/register', CREDENTIALS, format='json')
    assert response.status_code == 201
    api.credentials(HTTP_AUTHORIZATION='Bearer '+response.json()['token'])
    assert api.get('/api/quests').status_code == 200
    assert api.post('/api/logout').status_code == 204
    assert api.get('/api/quests').status_code == 401


@pytest.mark.django_db
def test_demo_and_register(client):
    assert '13 дней' in client.get('/').content.decode()
    identity = client.session['_auth_user_id']
    assert Client().get('/').wsgi_request.user.pk != int(identity)
    assert client.post('/register', CREDENTIALS).status_code == 302
    assert client.get('/').context['stats']['total'] == 0
    assert 'Регистрация' in client.get('/feed').content.decode()
    client.post('/logout')
    assert client.get('/feed').status_code == 302
    assert client.post('/login', CREDENTIALS).status_code == 302
    assert client.get('/achievements').status_code == 200


def test_csrf(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    assert client.post('/api/quests', DATA).status_code == 403


def test_admin(user, client):
    client.force_login(user)
    assert client.get('/admin/').status_code == 302
    admin = User.objects.create_superuser('admin@example.org', 'sample-secret', name='Админ')
    client.force_login(admin)
    for path in ['', 'quests/user/', 'quests/user/add/', f'quests/user/{user.pk}/change/',
                 'quests/quest/', 'quests/completion/', 'quests/activity/']:
        assert client.get('/admin/'+path).status_code == 200


def test_cleanup(user):
    guest = demo()
    User.objects.filter(pk=guest.pk).update(date_joined=timezone.now()-timedelta(days=8))
    call_command('cleanup_demo')
    assert list(User.objects.all()) == [user]


@pytest.mark.django_db(transaction=True)
def test_parallel_clicks():
    player = User.objects.create_user('parallel@example.org', name='Игрок')
    quest = player.quests.create(**DATA)
    barrier = Barrier(2)

    def click():
        try:
            client = APIClient()
            client.force_authenticate(player)
            barrier.wait(timeout=10)
            return client.post(f'/api/quests/{quest.pk}/check').status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: click(), range(2)))
    assert sorted(results) == [200, 409]
    assert quest.completions.count() == 1
    assert dashboard.build(player)['stats']['total'] == 50


def test_profile_form(client, user):
    assert client.get('/profile').status_code == 302
    client.force_login(user)
    assert client.get('/profile').status_code == 200
    assert client.post('/profile', {'name': ' '}).context['form'].errors
    response = client.post('/profile', {'name': '  Анна   М. ', 'weekly_goal': 4, 'is_staff': True})
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.name == 'Анна М.' and not user.is_staff


def test_weekly_goal(client, user):
    client.force_login(user)
    for value in [0, 8]:
        form = client.post('/profile', {'name': 'Анна', 'weekly_goal': value}).context['form']
        assert 'weekly_goal' in form.errors
    client.post('/profile', {'name': 'Анна', 'weekly_goal': 3})
    user.refresh_from_db()
    for _ in range(2):
        Completion.objects.create(quest=user.quests.create(**DATA))
    stats = dashboard.build(user)['stats']
    assert (stats['goal'], stats['active_days']) == (3, 1)


@pytest.mark.django_db
def test_tags_in_one_query(django_assert_num_queries):
    from .serializers import QuestSerializer

    ids = list(Tag.objects.values_list('id', flat=True))
    for n in (1, 6):
        serializer = QuestSerializer(data={**DATA, 'tags': ids[:n]})
        with django_assert_num_queries(1):
            assert serializer.is_valid(), serializer.errors
        assert len(serializer.validated_data['tags']) == n
    for bad in ([ids[0], ids[0]], [max(ids)+1], ids + [10]):
        assert not QuestSerializer(data={**DATA, 'tags': bad}).is_valid()


def test_different_level_strategy(user):
    from .services import Dashboard

    class TrainingLevels(LinearLevels):
        step = 50

    Completion.objects.create(quest=user.quests.create(**DATA))
    normal = dashboard.build(user)['stats']
    training = Dashboard(TrainingLevels()).build(user)['stats']
    assert normal['total'] == training['total'] == 50
    assert normal['level'] == 1 and training['level'] == 2


def test_profile_events_ignore_login_and_unchanged_data(client, user):
    client.force_login(user)
    assert user.activities.count() == 1
    client.post('/profile', {'name': user.name, 'weekly_goal': user.weekly_goal})
    assert user.activities.count() == 1
    client.post('/profile', {'name': user.name, 'weekly_goal': 2})
    assert user.activities.first().action == 'Цель изменена'
    assert user.activities.first().subject == user


def test_archive_event_sequence(user):
    from .services import set_archived

    quest = user.quests.create(**DATA)
    set_archived(quest, True)
    assert not user.quests.active().exists()
    assert user.quests.archived().get() == quest
    set_archived(quest, False)
    assert user.quests.active().get() == quest
    assert list(user.activities.order_by('id').values_list('action', flat=True)) == [
        'Регистрация', 'Квест создан', 'В архиве', 'Квест восстановлен',
    ]


def test_feed_filter(client, user):
    client.force_login(user)
    entry = Completion.objects.create(quest=user.quests.create(**DATA))
    entry.delete()
    events = client.get('/feed?filter=xp').context['events']
    assert [event.change for event in events] == [-50, 50]


def test_last_seen_middleware(client, user):
    client.force_login(user)
    assert user.last_seen is None
    client.get('/profile')
    user.refresh_from_db()
    first = user.last_seen
    assert first is not None
    client.get('/profile')
    user.refresh_from_db()
    assert user.last_seen == first


def test_export_gate(client, user):
    assert client.get('/profile/export').status_code == 302
    client.get('/')
    assert client.get('/profile/export').status_code == 403
    client.force_login(user)
    Completion.objects.create(quest=user.quests.create(**DATA))
    result = client.get('/profile/export')
    assert result.status_code == 200
    assert result.json()['stats']['total'] == 50
    assert len(result.json()['completions']) == 1


def test_api_journal_and_detail(api, user):
    response = api.post('/api/quests', DATA, format='json')
    path = '/api/quests/' + str(response.json()['id'])
    assert api.get(path).json()['title'] == 'Читать книгу'
    api.post(path + '/check')
    feed = api.get('/api/feed?filter=xp').json()
    assert [entry['change'] for entry in feed['events']['data']] == [50]
    assert api.get('/api/quests').json()['stats']['goal'] == user.weekly_goal


def test_anonymous_api_cannot_create_quests(db):
    assert APIClient().post('/api/quests', DATA).status_code == 401
    assert Quest.objects.count() == 0
