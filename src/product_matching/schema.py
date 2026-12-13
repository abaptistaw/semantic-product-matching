from dataclasses import dataclass, field
from typing import Mapping

@dataclass(frozen=True)
class Product:
    sku: str
    category: str
    brand: str
    description: str
    attrs: Mapping[str, str]

@dataclass(frozen=True)
class Request:
    id: str
    text: str
    expected_sku: str | None
    expected_status: str
    scenario: str
    category: str
    split: str

@dataclass(frozen=True)
class Constraints:
    category: str | None
    brand: str | None
    sku: str | None
    attrs: Mapping[str, str] = field(default_factory=dict)
    problems: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

@dataclass(frozen=True)
class Candidate:
    product: Product
    score: float
    compatible: bool
    reasons: tuple[str, ...]

@dataclass(frozen=True)
class MatchResult:
    method: str
    status: str
    selected_sku: str | None
    candidates: tuple[Candidate, ...]
    explanation: str
    notes: tuple[str, ...] = ()
