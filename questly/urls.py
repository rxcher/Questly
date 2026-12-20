from django.contrib import admin
from django.urls import path

from quests import api, views

urlpatterns = [
    path('', views.home, name='home'),
    path('profile', views.profile, name='profile'),
    path('profile/export', views.export_progress, name='export-progress'),
    path('login', views.account, name='login'),
    path('register', views.account, {'register': True}, name='register'),
    path('logout', views.signout, name='logout'),
    path('feed', views.feed, name='feed'),
    path('achievements', views.achievements, name='achievements'),
    path('up', views.health),
    path('admin/', admin.site.urls),
    path('api/register', api.AccountAPI.as_view(register=True)),
    path('api/login', api.AccountAPI.as_view()),
    path('api/logout', api.LogoutAPI.as_view()),
    path('api/quests', api.QuestList.as_view()),
    path('api/quests/<int:pk>', api.QuestDetail.as_view()),
    path('api/quests/<int:pk>/check', api.Check.as_view()),
    path('api/quests/<int:pk>/restore', api.Restore.as_view()),
    path('api/feed', api.FeedAPI.as_view()),
]
