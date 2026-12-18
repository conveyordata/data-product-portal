import os
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from deepeval.config.settings import get_settings

from evals.assistant.grading import judge_model
from evals.assistant.score import (
    HERE,
    USERS,
    give_consent,
    load_cases,
    report,
    select_cases,
    trial_params,
)


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("assistant eval")
    group.addoption("--portal", default="http://localhost:5050")
    group.addoption("--cases", type=Path, default=HERE / "journeys.json")
    group.addoption("--models", default="anthropic/claude-haiku-5.5")
    group.addoption("--reps", type=int, default=3)
    group.addoption("--only")
    group.addoption("--split", choices=["dev", "holdout"])
    group.addoption("--run")
    group.addoption("--no-judge", dest="judge", action="store_false")
    group.addoption("--no-phoenix", dest="phoenix", action="store_false")
    group.addoption("--phoenix-url", default="http://localhost:6006")


def pytest_configure(config: pytest.Config) -> None:
    if get_settings().CONFIDENT_API_KEY:
        raise pytest.UsageError("Unset CONFIDENT_API_KEY: results stay local")


def _selected(config: pytest.Config) -> list[dict[str, Any]]:
    return select_cases(
        load_cases(config.getoption("cases"))[1],
        config.getoption("only"),
        config.getoption("split"),
    )


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "case" in metafunc.fixturenames:
        options = metafunc.config.getoption
        metafunc.parametrize(
            ("model", "case", "rep"),
            trial_params(
                _selected(metafunc.config), options("models"), options("reps")
            ),
        )


@pytest.fixture(scope="session")
def eval_run(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    option = request.config.getoption
    version, dataset = load_cases(option("cases"))
    cases = _selected(request.config)
    stamp = datetime.now(UTC)
    meta = {
        "run": option("run") or f"{stamp:%H%M}",
        "dataset": option("cases").stem,
        "dataset_version": version,
        "split": option("split"),
        "git_sha": subprocess.run(  # noqa: S603
            ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
            capture_output=True,
            text=True,
        ).stdout.strip(),
        "timestamp": stamp.isoformat(),
        "reps": option("reps"),
        "judge": os.environ.get("JUDGE_MODEL", "openai/gpt-oss-120b")
        if option("judge")
        else None,
    }
    trials: dict[str, dict[str, list[dict[str, Any]]]] = {}
    with httpx.Client(base_url=option("portal"), timeout=600) as client:
        for user in {USERS[c["user"]] for c in cases}:
            give_consent(client, user)
        yield {
            "client": client,
            "judge": judge_model() if option("judge") else None,
            "run": meta["run"],
            "trials": trials,
        }
    phoenix = option("phoenix_url") if option("phoenix") else None
    for model, by_case in trials.items():
        report(meta, model, dataset, by_case, phoenix)
