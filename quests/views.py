from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .forms import LoginForm, ProfileForm, RegisterForm
from .models import Completion, Quest
from .permissions import Gate
from .services import dashboard, demo, journal, streak


def limited(request, action):
    key = f"{action}:{request.META.get('REMOTE_ADDR')}"
    cache.add(key, 0, 60)
    return cache.incr(key) > 20


@never_cache
@require_GET
def home(request):
    if not request.user.is_authenticated:
        if limited(request, 'demo'):
            return HttpResponse('Повторите попытку через минуту.', status=429)
        login(request, demo())
    return render(request, 'home.html', {
        **dashboard.build(request.user), 'zone': settings.TIME_ZONE,
        'icons': Quest.ICONS.items(),
        'difficulties': [(k, v, Quest.REWARDS[k]) for k, v in Quest.DIFFICULTIES.items()],
    })


@login_required
def achievements(request):
    return render(request, 'achievements.html', dashboard.build(request.user))


@login_required
def feed(request):
    xp_only = request.GET.get('filter') == 'xp'
    events, archive = journal(request.user, request.GET.get('page'), xp_only)
    days = Completion.objects.filter(quest__user=request.user).values_list('day', flat=True)
    return render(request, 'feed.html', {
        'events': events, 'archive': archive, 'xp_only': xp_only,
        'stats': {'streak': streak(set(days), timezone.localdate())},
    })


@require_http_methods(['GET', 'POST'])
def account(request, register=False):
    form_class = RegisterForm if register else LoginForm
    form = form_class(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        if limited(request, 'auth'):
            return HttpResponse('Повторите попытку через минуту.', status=429)
        if form.is_valid() and (not register or form.register()):
            login(request, form.user)
            return redirect('home')
    return render(request, 'auth.html', {'register': register, 'form': form, 'auth_page': True})


@require_POST
def signout(request):
    logout(request)
    return redirect('login')


def health(request):
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
    return HttpResponse('OK')


@login_required
@require_http_methods(['GET', 'POST'])
def profile(request):
    data = request.POST if request.method == 'POST' else None
    form = ProfileForm(data, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        if form.has_changed():
            with transaction.atomic():
                form.instance.save(update_fields=form.changed_data)
        return redirect('home')
    return render(request, 'profile.html', {'form': form, 'can_export': Gate.can_export(request.user)})


@login_required
@require_GET
def export_progress(request):
    if not Gate.can_export(request.user):
        raise PermissionDenied
    history = Completion.objects.filter(quest__user=request.user).order_by('-day', 'id')
    result = {
        'stats': dashboard.build(request.user)['stats'],
        'completions': list(history.values('day', 'quest__title', 'xp')),
    }
    return JsonResponse(result, json_dumps_params={'ensure_ascii': False, 'indent': 2},
                        headers={'Content-Disposition': 'attachment; filename="questly-progress.json"'})
