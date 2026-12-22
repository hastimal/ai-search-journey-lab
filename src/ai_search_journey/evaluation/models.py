"""Machine-readable result schema for Search Journey evaluations."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, computed_field

EVALUATION_SCHEMA_VERSION = "1.0"


class MetricStatus(str, Enum):
    """Outcome of a single metric against its (optional) threshold."""

    PASS = "pass"
    FAIL = "fail"
    INFO = "info"  # Computed, but no threshold configured
    NOT_APPLICABLE = "not_applicable"  # Not measurable for this journey (e.g. no answer)


class MetricThreshold(BaseModel):
    """Inclusive bounds a metric value must fall within to pass."""

    min_value: Optional[float] = None
    max_value: Optional[float] = None

    def check(self, value: float) -> bool:
        """Return True if value satisfies both configured bounds."""
        if self.min_value is not None and value < self.min_value:
            return False
        if self.max_value is not None and value > self.max_value:
            return False
        return True


class MetricResult(BaseModel):
    """A single computed quality metric."""

    name: str
    value: Optional[float] = None
    status: MetricStatus = MetricStatus.INFO
    numerator: Optional[int] = None
    denominator: Optional[int] = None
    threshold: Optional[MetricThreshold] = None
    description: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


class CheckResult(BaseModel):
    """A single structural expectation check (e.g. from a regression dataset case)."""

    name: str
    passed: bool
    expected: Any = None
    actual: Any = None
    message: str = ""


class EvaluationResult(BaseModel):
    """Evaluation of one Search Journey execution."""

    schema_version: str = EVALUATION_SCHEMA_VERSION
    case_id: Optional[str] = None
    category: Optional[str] = None
    question: str
    top_n: int = 3
    metrics: list[MetricResult] = Field(default_factory=list)
    checks: list[CheckResult] = Field(default_factory=list)
    error: Optional[str] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        """True when no metric failed its threshold, every check passed, and no error occurred."""
        if self.error:
            return False
        if any(m.status == MetricStatus.FAIL for m in self.metrics):
            return False
        return all(c.passed for c in self.checks)

    def metric(self, name: str) -> Optional[MetricResult]:
        """Look up a metric by name."""
        return next((m for m in self.metrics if m.name == name), None)


class EvaluationReport(BaseModel):
    """Aggregated results across many evaluated journeys (e.g. a dataset run)."""

    schema_version: str = EVALUATION_SCHEMA_VERSION
    dataset_id: Optional[str] = None
    results: list[EvaluationResult] = Field(default_factory=list)
    stability: Optional[MetricResult] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total(self) -> int:
        """Number of evaluated cases."""
        return len(self.results)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed_count(self) -> int:
        """Number of cases that passed."""
        return sum(1 for r in self.results if r.passed)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        """True when every case passed."""
        return self.passed_count == self.total
