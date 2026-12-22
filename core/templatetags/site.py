from django import template

from core import formatting

register = template.Library()

register.filter("money", formatting.money)
register.filter("clock", formatting.clock, expects_localtime=True)
register.filter("day", formatting.day, expects_localtime=True)
