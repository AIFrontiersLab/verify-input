"""Typed messages and runtime checks for the expense agent."""
import re
from dataclasses import dataclass

from .documents import ContractError


def check_money(currency, cents):
    if currency not in ("USD", "EUR"):
        raise ContractError("expected USD or EUR")
    if type(cents) is not int or not 0 < cents <= 100_000_000:
        raise ContractError("expected 1 to 100000000 integer cents")


def check_key(key):
    if not isinstance(key, str) or not re.fullmatch(r"R-[0-9]{3}", key):
        raise ContractError("expected receipt key R-000 through R-999")


@dataclass(frozen=True)
class Lookup:
    key: str

    def __post_init__(self):
        check_key(self.key)


@dataclass(frozen=True)
class Claim:
    currency: str
    cents: int

    def __post_init__(self):
        check_money(self.currency, self.cents)


@dataclass(frozen=True)
class Receipt:
    key: str
    merchant: str
    currency: str
    cents: int


def verify_result(query: Lookup, result: Receipt):
    if not isinstance(result, Receipt) or result.key != query.key:
        raise ContractError("unexpected receipt response")
    if not isinstance(result.merchant, str) or not result.merchant.strip():
        raise ContractError("missing merchant")
    check_money(result.currency, result.cents)
