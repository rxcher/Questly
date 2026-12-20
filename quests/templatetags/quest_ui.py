import json

from django import template
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def icon(name):
    return format_html('<svg class="icon" aria-hidden="true"><use href="/static/icons.svg#{}"/></svg>', name)


@register.filter
def days(n):
    if 11 <= n % 100 <= 14:
        unit = 'дней'
    elif n % 10 == 1:
        unit = 'день'
    elif n % 10 in (2, 3, 4):
        unit = 'дня'
    else:
        unit = 'дней'
    return f'{n} {unit}'


@register.filter
def editor(q):
    return json.dumps({key: q[key] for key in ('id', 'icon', 'title', 'difficulty', 'tags')}, ensure_ascii=False)
