from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Sum

from .models import Activity, Completion, Quest, Tag, User
from .services import set_archived, dashboard

admin.site.site_header = 'Questly · Администрирование'
admin.site.site_title = 'Questly'
admin.site.index_title = 'Управление приложением'


class AddAccount(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('email', 'name')


@admin.register(User)
class Accounts(UserAdmin):
    add_form = AddAccount
    list_display = ('email', 'name', 'xp', 'level', 'demo', 'is_active', 'is_staff')
    list_filter = ('demo', 'is_staff', 'is_active')
    search_fields = ('email', 'name')
    ordering = ('email',)
    readonly_fields = ('demo', 'last_login', 'date_joined')
    fieldsets = (
        (None, {'fields': ('email', 'name', 'weekly_goal', 'password', 'demo')}),
        ('Доступ', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('История', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = ((None, {'fields': ('email', 'name', 'password1', 'password2')}),)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(points=Sum('quests__completions__xp', default=0))

    @admin.display(description='Опыт', ordering='points')
    def xp(self, obj):
        return obj.points

    @admin.display(description='Уровень', ordering='points')
    def level(self, obj):
        return dashboard.levels.calculate(obj.points)['level']


@admin.register(Quest)
class Quests(admin.ModelAdmin):
    list_display = ('title', 'user', 'difficulty', 'reward', 'archived_at')
    list_filter = ('difficulty', 'tags', 'archived_at')
    list_select_related = ('user',)
    search_fields = ('title', 'user__email')
    readonly_fields = ('created_at', 'archived_at')
    actions = ('archive', 'restore')

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields + (('user',) if obj else ())

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description='В архив', permissions=['change'])
    @transaction.atomic
    def archive(self, request, queryset):
        for quest in queryset.filter(archived_at=None).select_for_update():
            set_archived(quest, True)

    @admin.action(description='Восстановить', permissions=['change'])
    @transaction.atomic
    def restore(self, request, queryset):
        for quest in queryset.filter(archived_at__isnull=False).select_for_update():
            set_archived(quest, False)


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Activity)
class History(ReadOnly):
    list_display = ('user', 'title', 'action', 'change', 'created_at')
    list_filter = ('action',)
    search_fields = ('user__email', 'title')
    list_select_related = ('user',)


@admin.register(Completion)
class Marks(ReadOnly):
    list_display = ('quest', 'day', 'xp')
    list_select_related = ('quest',)
    search_fields = ('quest__title', 'quest__user__email')
    date_hierarchy = 'day'


admin.site.register(Tag)
