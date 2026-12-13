"""Synthetic receipt archive with itemized totals."""
from typing import Protocol

from .contracts import Lookup, Receipt, verify_result
from .documents import ContractError


class ToolError(Exception):
    """A lookup could not return a receipt."""


class ReceiptTool(Protocol):
    def lookup(self, query: Lookup) -> Receipt:
        ...


def parse_receipt(record):
    fields = {"key", "merchant", "currency", "items", "tax", "total"}
    if not isinstance(record, dict) or set(record) != fields:
        raise ContractError("invalid receipt fields")
    query = Lookup(record["key"])
    items = record["items"]
    if not isinstance(items, list) or not items or any(
            type(cost) is not int or cost <= 0 for cost in items):
        raise ContractError("expected positive integer item prices")
    tax = record["tax"]
    if type(tax) is not int or tax < 0:
        raise ContractError("expected nonnegative integer tax")
    receipt = Receipt(query.key, record["merchant"], record["currency"], record["total"])
    verify_result(query, receipt)
    if sum(items) + tax != receipt.cents:
        raise ContractError("items plus tax differ from total")
    return receipt


class Archive:
    def __init__(self, records):
        if not isinstance(records, list):
            raise ContractError("expected receipt array")
        self.index = {}
        for row, record in enumerate(records, 1):
            try:
                receipt = parse_receipt(record)
                if receipt.key in self.index:
                    raise ContractError("duplicate receipt key")
                self.index[receipt.key] = receipt
            except ContractError as exc:
                raise ContractError(f"archive row {row}: {exc}") from exc

    def lookup(self, query: Lookup) -> Receipt:
        try:
            return self.index[query.key]
        except KeyError:
            raise ToolError("receipt not found") from None
