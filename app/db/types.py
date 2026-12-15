"""Exact Decimal types for SQLite and other SQLAlchemy dialects."""

from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import Numeric, String
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


class ExactDecimal(TypeDecorator[Decimal]):
    """Store fixed-point decimals as text in SQLite and Numeric elsewhere."""

    impl = Numeric
    cache_ok = True

    def __init__(self, precision: int, scale: int) -> None:
        self.precision = precision
        self.scale = scale
        super().__init__(precision=precision, scale=scale, asdecimal=True)

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "sqlite":
            return dialect.type_descriptor(String(length=self.precision + 2))
        return dialect.type_descriptor(
            Numeric(precision=self.precision, scale=self.scale, asdecimal=True)
        )

    def process_bind_param(self, value: Decimal | str | int | None, dialect: Dialect) -> str | Decimal | None:
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError("float values are not accepted for exact decimal columns")
        try:
            decimal_value = value if isinstance(value, Decimal) else Decimal(value)
        except (InvalidOperation, TypeError, ValueError) as error:
            raise TypeError("exact decimal columns require Decimal, string, or integer values") from error
        quantum = Decimal(1).scaleb(-self.scale)
        decimal_value = decimal_value.quantize(quantum)
        if dialect.name == "sqlite":
            return format(decimal_value, f".{self.scale}f")
        return decimal_value

    def process_result_value(self, value: Any, dialect: Dialect) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError("SQLite returned a float for an exact decimal column")
        return value if isinstance(value, Decimal) else Decimal(str(value))


class Money(ExactDecimal):
    """Money stored at the specification's Numeric(14, 2) precision."""

    cache_ok = True

    def __init__(self) -> None:
        super().__init__(precision=14, scale=2)


class RateOrQuantity(ExactDecimal):
    """Rate and quantity stored at Numeric(18, 6) precision."""

    cache_ok = True

    def __init__(self) -> None:
        super().__init__(precision=18, scale=6)
