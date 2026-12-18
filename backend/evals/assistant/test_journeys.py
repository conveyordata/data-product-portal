from typing import Any

import pytest

from evals.assistant.score import run_trial


def test_journey(
    model: str, case: dict[str, Any], rep: int, eval_run: dict[str, Any]
) -> None:
    session_id = f"{eval_run['run']}:{case['id']}:{model}:{rep}"
    trial = run_trial(eval_run["client"], case, model, session_id, eval_run["judge"])
    eval_run["trials"].setdefault(model, {}).setdefault(case["id"], []).append(trial)
    if not trial["passed"]:
        pytest.fail("; ".join(f for t in trial["turns"] for f in t["failures"]))
