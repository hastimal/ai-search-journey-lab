"""Run a regression dataset offline (fixtures) or live (real APIs) and build a report."""

from pathlib import Path
from typing import Awaitable, Callable, Optional

from ai_search_journey.evaluation.dataset import (
    RegressionCase,
    RegressionDataset,
    check_expectations,
    load_dataset,
)
from ai_search_journey.evaluation.evaluator import evaluate_journey
from ai_search_journey.evaluation.fixtures import build_offline_journey, load_fixture
from ai_search_journey.evaluation.models import EvaluationReport, EvaluationResult
from ai_search_journey.models import JourneyResult

LiveRunner = Callable[[str], Awaitable[JourneyResult]]


def evaluate_case(
    result: JourneyResult,
    case: RegressionCase,
    *,
    offline: bool = False,
) -> EvaluationResult:
    """Evaluate one journey against a dataset case's metric thresholds and expectations."""
    return evaluate_journey(
        result,
        case_id=case.id,
        category=case.category.value,
        top_n=case.top_n,
        thresholds=case.thresholds(offline=offline),
        checks=check_expectations(result, case, offline=offline),
    )


def run_offline_case(case: RegressionCase, dataset_dir: Path) -> EvaluationResult:
    """Replay a case's fixture through the deterministic pipeline and evaluate it."""
    if case.fixture is None:
        raise ValueError(f"Case {case.id} has no fixture and cannot run offline.")
    fixture = load_fixture(dataset_dir / case.fixture)
    return evaluate_case(
        build_offline_journey(fixture, top_n=case.top_n), case, offline=True
    )


async def run_dataset(
    dataset: RegressionDataset | str | Path,
    *,
    dataset_dir: Optional[Path] = None,
    live_runner: Optional[LiveRunner] = None,
    case_ids: Optional[set[str]] = None,
) -> EvaluationReport:
    """Evaluate dataset cases and return a machine-readable report.

    Without ``live_runner`` only offline (fixture-backed) cases run. With one, every selected
    case runs live through ``live_runner(query)``. Failures inside a case are recorded on that
    case's result instead of aborting the whole run.
    """
    if not isinstance(dataset, RegressionDataset):
        dataset_dir = dataset_dir or Path(dataset).resolve().parent
        dataset = load_dataset(dataset)
    dataset_dir = dataset_dir or Path.cwd()

    results: list[EvaluationResult] = []
    for case in dataset.cases:
        if case_ids is not None and case.id not in case_ids:
            continue
        if live_runner is None and not case.offline:
            continue
        try:
            if live_runner is not None:
                results.append(evaluate_case(await live_runner(case.query), case))
            else:
                results.append(run_offline_case(case, dataset_dir))
        except Exception as exc:  # noqa: BLE001 - one broken case must not hide the others
            results.append(
                EvaluationResult(
                    case_id=case.id,
                    category=case.category.value,
                    question=case.query,
                    top_n=case.top_n,
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
    return EvaluationReport(dataset_id=dataset.dataset_id, results=results)
