"""Common detector contract. Every check emits a flag, a number, a threshold
where applicable, an availability state and a human reason."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CheckResult:
    name: str
    label: str
    available: bool
    flag: bool = False
    warn: bool = False
    value: float = 0.0
    threshold: float | None = None
    reason: str = ""
    detail: dict[str, Any] = field(default_factory=dict)


class Detector:
    name = "base"
    label = "Base check"

    def reset(self) -> None:
        pass

    def update(self, attacked: dict, raw: dict, now: float, dt: float, settings) -> CheckResult:
        raise NotImplementedError
