from django import template
from crm.services import place_public
register=template.Library()
@register.simple_tag
def actor_place_text(actor):return place_public.actor_text(actor)
@register.simple_tag
def person_place_text(edge):return place_public.person_text(edge)
