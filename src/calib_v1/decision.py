"""Typed decision interface for calibration triggering."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping


class Decision(str, Enum):
    TRIGGER = "trigger_calibration"
    DEFER = "defer"


@dataclass(frozen=True)
class ThresholdTrigger:
    """Inspectable reference policy for one validated scalar feature."""

    feature: str
    threshold: float
    trigger_below: bool = True

    def decide(self, evidence: Mapping[str, float]) -> Decision:
        if self.feature not in evidence:
            raise KeyError(f"missing trigger feature {self.feature!r}")
        value = float(evidence[self.feature])
        should_trigger = value < self.threshold if self.trigger_below else value > self.threshold
        return Decision.TRIGGER if should_trigger else Decision.DEFER
