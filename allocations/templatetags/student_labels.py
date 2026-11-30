"""Template filters that show a student's gender and ethnicity codes as words."""

from django import template

register = template.Library()

GENDER_LABELS = {
    0: 'Not given',
    1: 'Woman',
    2: 'Man',
    3: 'Other/Non-binary',
}

ETHNICITY_LABELS = {
    0: 'Not given',
    1: 'Asian or Asian British',
    2: 'Black, Black British, Caribbean or African',
    3: 'Mixed or multiple ethnic groups',
    4: 'White',
    5: 'Other ethnic group',
}


@register.filter
def gender_label(code):
    """Return the name of a gender code, or '-' if the student has none."""
    return _label(GENDER_LABELS, code)


@register.filter
def ethnicity_label(code):
    """Return the name of an ethnicity code, or '-' if the student has none."""
    return _label(ETHNICITY_LABELS, code)


def _label(labels, code):
    """Look up a code's name, falling back to the code itself if it is unknown."""
    if code is None:
        return '-'
    return labels.get(code, str(code))
