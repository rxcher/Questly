from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .forms import LoginForm, RegisterForm
from .models import Quest
from .permissions import BearerToken, QuestPolicy
from .serializers import QuestSerializer
from .services import dashboard, journal, quest_data, set_archived, toggle


class AccountAPI(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]
    register = False

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({'detail': 'Ожидается JSON-объект.'}, status=400)
        form = (RegisterForm if self.register else LoginForm)(request.data)
        if not form.is_valid() or (self.register and not form.register()):
            return Response(form.errors, status=422)
        user = form.user
        token, _ = Token.objects.get_or_create(user=user)
        return Response({'token': token.key, 'user': {'id': user.pk, 'name': user.name, 'email': user.email}},
                        status=201 if self.register else 200)


class LogoutAPI(APIView):
    authentication_classes = [BearerToken]

    def post(self, request):
        request.auth.delete()
        return Response(status=204)


class QuestList(APIView):
    def get(self, request):
        return Response(dashboard.build(request.user))

    @transaction.atomic
    def post(self, request):
        serializer = QuestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=422)
        quest = serializer.save(user=request.user)
        return Response(quest_data(quest), status=201)


class OwnedQuestMixin:
    """Shared object lookup, permission check and lock for write requests."""
    permission_classes = [IsAuthenticated, QuestPolicy]

    def current(self, request, pk, include_archive=False):
        queryset = Quest.objects.all()
        if request.method not in ('GET', 'HEAD'):
            queryset = queryset.select_for_update()
        quest = get_object_or_404(queryset, pk=pk)
        self.check_object_permissions(request, quest)
        if quest.archived_at and not include_archive:
            raise NotFound()
        return quest


class QuestDetail(OwnedQuestMixin, APIView):
    def get(self, request, pk):
        return Response(quest_data(self.current(request, pk)))

    @transaction.atomic
    def put(self, request, pk):
        quest = self.current(request, pk)
        serializer = QuestSerializer(quest, data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=422)
        return Response(quest_data(serializer.save(tags=serializer.validated_data.get('tags', []))))

    @transaction.atomic
    def delete(self, request, pk):
        set_archived(self.current(request, pk), True)
        return Response({'archived': True})


class Restore(OwnedQuestMixin, APIView):
    @transaction.atomic
    def post(self, request, pk):
        set_archived(self.current(request, pk, include_archive=True), False)
        return Response({'archived': False})


class Check(OwnedQuestMixin, APIView):
    @transaction.atomic
    def post(self, request, pk):
        return Response({'change': toggle(self.current(request, pk), True)})

    @transaction.atomic
    def delete(self, request, pk):
        return Response({'change': toggle(self.current(request, pk), False)})


class FeedAPI(APIView):
    def get(self, request):
        page, archive = journal(
            request.user, request.query_params.get('page'), request.query_params.get('filter') == 'xp'
        )
        return Response({
            'events': {'current_page': page.number, 'has_more': page.has_next(),
                       'data': list(page.object_list.values('id', 'title', 'action', 'change', 'created_at'))},
            'archive': list(archive.values('id', 'title', 'archived_at')),
        })
