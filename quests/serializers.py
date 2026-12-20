from rest_framework import serializers

from .models import Quest, Tag


class QuestSerializer(serializers.ModelSerializer):
    tags = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
        max_length=6, required=False,
    )

    class Meta:
        model = Quest
        fields = ('title', 'icon', 'difficulty', 'tags')

    def validate_tags(self, tags):
        if len(tags) != len(set(tags)):
            raise serializers.ValidationError('Выберите до шести разных тегов.')
        found = Tag.objects.in_bulk(tags)
        if len(found) != len(tags):
            raise serializers.ValidationError('Такого тега нет в списке.')
        return [found[pk] for pk in tags]

    def validate_title(self, value):
        return ' '.join(value.split())
