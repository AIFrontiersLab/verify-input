"""Read and fingerprint the same bytes, rejecting ambiguous JSON."""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


class ContractError(ValueError):
    """A document or record violates the expected contract."""


@dataclass(frozen=True)
class Document:
    data: object
    sha256: str


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate JSON key")
        result[key] = value
    return result


def reject_number(value):
    raise ContractError("invalid JSON number")


def read_document(path: Path) -> Document:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ContractError(f"{path}: {exc.strerror}") from exc
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=reject_number)
    except json.JSONDecodeError as exc:
        raise ContractError(f"{path}: invalid JSON at {exc.lineno}:{exc.colno}") from exc
    except ContractError as exc:
        raise ContractError(f"{path}: {exc}") from exc
    except (ValueError, RecursionError) as exc:
        raise ContractError(f"{path}: invalid UTF-8 or unsupported JSON value") from exc
    return Document(data, hashlib.sha256(raw).hexdigest())
