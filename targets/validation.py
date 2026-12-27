"""UI and service share the exact target type/frequency contract."""
from django.core.exceptions import ValidationError

ALLOWED_KINDS = {
    'ordinary': ('monthly','annual','rolling','one_time'),
    'bill': ('monthly','annual'),
    'debt': ('rolling',),
    'savings': ('rolling',),
    'rent': ('annual',),
    'purchase': ('one_time',),
}
ROLE_SUBTYPE = {'debt':'debt','rent':'rent','savings':'savings'}
DISPLAY = {'monthly':'Monthly','annual':'Annual','rolling':'Rolling','one_time':'One-time'}


def validate_combination(role, subtype, kind, *, bills=False):
    if subtype not in ALLOWED_KINDS:
        raise ValidationError('Choose a target type from the list.')
    if kind not in ALLOWED_KINDS[subtype]:
        allowed=', '.join(DISPLAY[x] for x in ALLOWED_KINDS[subtype])
        raise ValidationError(f'{subtype.capitalize()} targets use {allowed} funding. Select a compatible frequency.')
    if bills and subtype != 'bill':
        raise ValidationError('A recurring bill must have the Recurring bill target type.')
    if role in ROLE_SUBTYPE and subtype != ROLE_SUBTYPE[role]:
        raise ValidationError(f'This category is reserved for {role} targets. Choose {role.capitalize()} as the target type.')
    if subtype in ROLE_SUBTYPE and role != subtype:
        raise ValidationError(f'{subtype.capitalize()} targets require a {subtype} category.')
    if bills and kind not in ('monthly','annual'):
        raise ValidationError('Recurring bills must renew monthly or annually.')
    return True
