"""Narx kalkulyatori hisobi.

    jami = birlik narxi × soni
         × (1 − pog'onali chegirma)       eng katta mos pog'ona olinadi
         × ko'paytuvchilar ko'paytmasi    tanlangan omillar, uskuna turi, format
    jami ≥ eng kam summa
    oraliq = jami × (1 ∓ oraliq foizi), 1000 so'mgacha yaxlitlanadi

Natija taxminiy: aniq narx shartnomada belgilanadi.
"""

from dataclasses import asdict, dataclass, field
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal

from .models import PriceModifier, PriceRule

STEP = Decimal(1000)
HUNDRED = Decimal(100)


def _round(value: Decimal, rounding=ROUND_HALF_UP) -> Decimal:
    return (value / STEP).quantize(Decimal(1), rounding=rounding) * STEP


@dataclass
class Quote:
    service_id: int
    service: str
    unit: str
    quantity: int
    unit_price: int
    subtotal: int
    discount_percent: str
    modifiers: list[tuple[str, str]] = field(default_factory=list)
    total: int = 0
    low: int = 0
    high: int = 0
    min_applied: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


def discount_for(rule: PriceRule, quantity: int) -> Decimal:
    tier = rule.tiers.filter(min_quantity__lte=quantity).order_by("-min_quantity").first()
    return tier.discount_percent if tier else Decimal(0)


def calculate(rule: PriceRule, quantity: int, modifiers: list[PriceModifier]) -> Quote:
    if quantity < 1:
        raise ValueError("quantity must be >= 1")
    subtotal = rule.base_price_per_unit * quantity
    discount = discount_for(rule, quantity)
    total = subtotal * (HUNDRED - discount) / HUNDRED
    for modifier in modifiers:
        total *= modifier.multiplier
    min_applied = total < rule.min_total
    if min_applied:
        total = rule.min_total
    total = _round(total)
    spread = Decimal(rule.spread_percent) / HUNDRED
    low = max(_round(total * (1 - spread), ROUND_FLOOR), rule.min_total)
    high = _round(total * (1 + spread), ROUND_CEILING)
    return Quote(
        service_id=rule.service_id,
        service=str(rule.service),
        unit=rule.unit,
        quantity=quantity,
        unit_price=int(rule.base_price_per_unit),
        subtotal=int(subtotal),
        discount_percent=_plain(discount),
        modifiers=[(m.name, _plain(m.multiplier)) for m in modifiers],
        total=int(total),
        low=int(low),
        high=int(high),
        min_applied=min_applied,
    )


def _plain(value: Decimal) -> str:
    """Decimal("10.00") → "10", Decimal("1.250") → "1.25" (ilmiy yozuvsiz)."""
    return format(value.normalize(), "f") if value else "0"
