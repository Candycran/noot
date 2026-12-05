"""Exact V1 money conversion and deterministic preliminary allocation.
No Django, database, browser arithmetic or network dependency.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
import re

# Supported V1 entry precision, not a universal claim about all token networks.
ASSET_SCALES = {'NGN': 2, 'USD': 2, 'GBP': 2, 'EUR': 2,
                'USDC': 6, 'USDT': 6, 'BTC': 8, 'ETH': 18}
BASE_SCALES = {code: ASSET_SCALES[code] for code in ('NGN','USD','GBP','EUR')}
MAX_MINOR = 9_000_000_000_000_000  # Day 5 finance.models.MAX_MINOR
PLAIN = re.compile(r'(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,18})?\Z', re.ASCII)


class MoneyError(ValueError):
    pass


def decimal_text(value, scale, label):
    if not isinstance(value, str) or len(value) > 37 or not PLAIN.fullmatch(value):
        raise MoneyError(f'{label}: enter a positive plain decimal without commas or exponents (up to 18 whole digits).')
    if '.' in value and len(value.split('.')[1]) > scale:
        raise MoneyError(f'{label}: at most {scale} decimal places are allowed.')
    number = Decimal(value)
    if number <= 0:
        raise MoneyError(f'{label} must be greater than zero.')
    canonical = value.rstrip('0').rstrip('.') if '.' in value else value
    return number, canonical


@dataclass(frozen=True)
class Conversion:
    currency: str
    base_currency: str
    quantity_text: str
    rate_text: str
    base_minor: int
    minor_scale: int


def convert(currency, quantity, rate, base_currency, minor_scale):
    if (not isinstance(currency, str) or not isinstance(base_currency, str)
            or currency not in ASSET_SCALES or base_currency not in BASE_SCALES):
        raise MoneyError('Choose a supported income and reporting currency.')
    if type(minor_scale) is not int or minor_scale != BASE_SCALES[base_currency]:
        raise MoneyError('The reporting currency precision is invalid.')
    qty, qty_text = decimal_text(quantity, ASSET_SCALES[currency], 'Amount')
    if currency == base_currency and rate == '':
        rate = '1'
    fx, fx_text = decimal_text(rate, 18, 'Exchange rate')
    if currency == base_currency and fx != 1:
        raise MoneyError('Exchange rate must be 1 when the income currency equals the reporting currency.')
    with localcontext() as ctx:
        ctx.prec = 80
        minor = int((qty * fx * (10 ** minor_scale)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    if not 1 <= minor <= MAX_MINOR:
        raise MoneyError('Converted amount rounds to zero or exceeds the permitted financial amount.')
    return Conversion(currency, base_currency, qty_text, fx_text, minor, minor_scale)


def format_minor(minor, scale):
    sign = '-' if minor < 0 else ''
    whole, fraction = divmod(abs(minor), 10 ** scale)
    return f'{sign}{whole:,}.{fraction:0{scale}d}' if scale else f'{sign}{whole:,}'


def split_minor(amount, weights):
    """weights: iterable of (stable_id, integer bps, tie_order). Exact conservation."""
    weights = list(weights)
    if (type(amount) is not int or not 0 <= amount <= MAX_MINOR or not weights
            or len({key for key, _, _ in weights}) != len(weights)
            or any(type(w) is not int or not 0 <= w <= 10000 or type(order) is not int
                   for _, w, order in weights)
            or sum(w for _, w, _ in weights) != 10000):
        raise MoneyError('Allocation weights must total exactly 100%.')
    pieces = [(key, *divmod(amount * w, 10000), order) for key, w, order in weights]
    result = {key: q for key, q, _, _ in pieces}
    remainder = amount - sum(result.values())
    for key, _, _, _ in sorted(pieces, key=lambda x: (-x[2], x[3], str(x[0])))[:remainder]:
        result[key] += 1
    assert sum(result.values()) == amount
    return result
