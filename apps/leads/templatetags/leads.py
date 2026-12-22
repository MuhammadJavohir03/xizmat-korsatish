from django import template

register = template.Library()


@register.filter
def getfield(form, name):
    return form[name]


@register.filter
def is_multiple(bound_field):
    return getattr(bound_field.field.widget, "allow_multiple_selected", False)
