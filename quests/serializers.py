from rest_framework import serializers

from .models import Quest, Tag


class QuestSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(queryset=Tag.objects.all(), many=True, required=False)

    class Meta:
        model = Quest
        fields = ('title', 'icon', 'difficulty', 'tags')

    def validate_tags(self, tags):
        if len(tags) != len(set(tags)) or len(tags) > 6:
            raise serializers.ValidationError('Выберите до шести разных тегов.')
        return tags

    def validate_title(self, value):
        return ' '.join(value.split())
