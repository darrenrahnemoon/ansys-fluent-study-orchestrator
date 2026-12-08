"""Interpret native Fluent update events and select the retained case/data pair."""

import math
from pathlib import Path
from typing import NotRequired, TypedDict
from xml.etree import ElementTree


class FluentUpdate(TypedDict):
    completed: bool
    iteration: NotRequired[int]
    residuals: NotRequired[dict[str, float]]


def retained_solution(directory: Path, iteration: int | None = None) -> dict[str, Path]:
    """Choose the solver pair, refusing stale or ambiguous checkpoints."""
    files = list(directory.iterdir()) if directory.is_dir() else []
    cases = [p for p in files if p.is_file() and p.name.endswith(".cas.h5")]
    data = [p for p in files if p.is_file() and p.name.endswith(".dat.h5")]
    if len(data) > 1 and iteration is not None:
        # Retried solves can have several data checkpoints. Use the final
        # iteration recorded by Fluent's native SolutionResult event stream.
        data = [
            path for path in data if path.name.removesuffix(".dat.h5").endswith(f"-{iteration:05d}")
        ]
    if len(data) != 1:
        raise RuntimeError(
            f"Expected one final Fluent data file in {directory}, found {list(data)}."
        )
    solution = data[0]
    stem = solution.name.removesuffix(".dat.h5")
    exact = [case for case in cases if case.name.removesuffix(".cas.h5") == stem]
    if len(exact) == 1:
        return {"case": exact[0], "data": solution}
    # Workbench appends the iteration to the data filename, such as FFF-1-00165
    # paired with FFF-1.cas.h5. Match that native suffix instead of picking by time.
    base, _, suffix = stem.rpartition("-")
    if not exact and len(suffix) >= 5 and suffix.isdecimal():
        iteration_matches = [case for case in cases if case.name.removesuffix(".cas.h5") == base]
        if len(iteration_matches) == 1:
            return {"case": iteration_matches[0], "data": solution}
    # Fluent-in-Workbench can reuse the setup output case when the solution
    # changes only data. Reuse that case only when it is the sole candidate.
    if len(cases) == 1 and (case := cases[0]).name.casefold().endswith("-setup-output.cas.h5"):
        return {"case": case, "data": solution}
    raise RuntimeError(
        f"No unambiguous Fluent case for {solution.name} in {directory}. Cases: {list(cases)}."
    )


def fluent_update_info(receipt: Path) -> FluentUpdate:
    # Fluent writes sibling <event> records without a top-level XML element.
    # Its completion event is about file readiness, not numerical convergence.
    events = ElementTree.fromstring(f"<events>{receipt.read_text(encoding='utf-8-sig')}</events>")
    names = {event.text for event in events.findall("event/EventName")}
    result: FluentUpdate = {
        "completed": {"CALCULATION-COMPLETE", "UpdateFinished"} <= names
        and "ErrorMessage" not in names
    }
    updates = [
        event
        for event in events.findall("event")
        if event.findtext("EventName") == "SolutionStatusUpdate"
    ]
    if updates:
        last = updates[-1]
        if iteration := last.findtext("CurrentIteration"):
            result["iteration"] = int(iteration)
        result["residuals"] = {
            item.tag.removeprefix("Residual-"): float(item.text)
            for item in last
            if item.tag.startswith("Residual-") and item.text and math.isfinite(float(item.text))
        }
    return result
