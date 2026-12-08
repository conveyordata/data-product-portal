"""Runs cases × MCP setups × models × reps in worker processes.

Each worker owns a portal database and resets it from the template before every
case, so cases never see each other's side effects.
"""

import asyncio
import json
import logging
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from evals.mcp.agent import AgentRun, run_agent
from evals.mcp.environment import TEMPLATE_DB, configure, recreate_database
from evals.mcp.grading import grade, snapshot

logger = logging.getLogger(__name__)

CASES_FILE = Path(__file__).resolve().parent / "cases.yaml"
MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5"}


@dataclass(frozen=True)
class Job:
    variant: str
    model: str
    case_id: str
    rep: int

    @property
    def key(self) -> str:
        return f"{self.variant}/{self.model}/{self.case_id}/{self.rep}"


def load_cases() -> dict[str, Any]:
    return yaml.safe_load(CASES_FILE.read_text())


def run(
    run_dir: Path,
    variants: list[str],
    models: list[str],
    case_ids: list[str],
    reps: int,
    workers: int,
    effort: str,
    timeout_s: int,
) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    config = {
        "variants": variants,
        "models": models,
        "cases": case_ids,
        "reps": reps,
        "effort": effort,
        "timeout_s": timeout_s,
    }
    (run_dir / "config.json").write_text(json.dumps(config, indent=2))
    jobs = [
        Job(variant, model, case_id, rep)
        for rep in range(reps)
        for case_id in case_ids
        for model in models
        for variant in variants
    ]
    todo = [job for job in jobs if job.key not in _done(run_dir)]
    logger.info("%d jobs, %d left, %d workers", len(jobs), len(todo), workers)
    (run_dir / "jobs.json").write_text(json.dumps([asdict(job) for job in todo]))
    processes = [
        subprocess.Popen(  # noqa: S603 - our own module
            [sys.executable, "-m", "evals.mcp", "worker", str(run_dir), str(index)]
            + [str(workers)]
        )
        for index in range(min(workers, len(todo)))
    ]
    for process in processes:
        process.wait()


def worker(run_dir: Path, index: int, workers: int) -> None:
    database = f"mcp_eval_w{index}"
    configure(database)
    config = json.loads((run_dir / "config.json").read_text())
    jobs = [Job(**job) for job in json.loads((run_dir / "jobs.json").read_text())]
    workdir = run_dir / f"workdir-{index}"
    workdir.mkdir(exist_ok=True)
    cases = load_cases()
    for job in jobs[index::workers]:
        case = next(c for c in cases["cases"] if c["id"] == job.case_id)
        persona = cases["personas"][case["persona"]]
        started = time.monotonic()
        try:
            recreate_database(database, TEMPLATE_DB)
            before = snapshot(persona["email"])
            agent_run = asyncio.run(
                asyncio.wait_for(
                    run_agent(
                        job.variant,
                        database,
                        MODELS[job.model],
                        config["effort"],
                        persona,
                        case["prompt"],
                        workdir,
                    ),
                    timeout=config["timeout_s"],
                )
            )
            _check(agent_run, MODELS[job.model])
            result = grade(
                case["checks"],
                persona["email"],
                agent_run.final_answer,
                before,
                snapshot(persona["email"]),
            )
            _write_result(run_dir, index, job, case, agent_run, result, started)
            logger.info("%s pass=%s", job.key, result["pass"])
        except Exception as error:  # noqa: BLE001 - recorded, the run goes on
            _append(
                run_dir / f"errors-w{index}.jsonl",
                {
                    "key": job.key,
                    **asdict(job),
                    "error_class": _error_class(error),
                    "error": str(error)[:2000],
                    "elapsed_s": round(time.monotonic() - started, 1),
                },
            )
            logger.warning("%s failed: %r", job.key, error)


def _check(agent_run: AgentRun, model: str) -> None:
    if agent_run.mcp_status != "connected":
        raise RuntimeError(f"MCP server status {agent_run.mcp_status}")
    if agent_run.is_error:
        raise RuntimeError(f"{agent_run.subtype}: {agent_run.final_answer[:1000]}")
    if model not in agent_run.model_usage:
        raise RuntimeError(
            f"Served by {list(agent_run.model_usage)}, requested {model}"
        )


def _error_class(error: Exception) -> str:
    if isinstance(error, TimeoutError):
        return "timeout"
    message = str(error).lower()
    if "limit" in message and any(
        word in message for word in ("usage", "rate", "hit your")
    ):
        return "rate_limited"
    return type(error).__name__


def _write_result(
    run_dir: Path,
    index: int,
    job: Job,
    case: dict[str, Any],
    agent_run: AgentRun,
    result: dict[str, Any],
    started: float,
) -> None:
    trace = (
        Path("traces") / job.variant / job.model / f"{job.case_id}_rep{job.rep}.json"
    )
    (run_dir / trace).parent.mkdir(parents=True, exist_ok=True)
    (run_dir / trace).write_text(json.dumps(agent_run.trace, indent=2))
    _append(
        run_dir / f"results-w{index}.jsonl",
        {
            "key": job.key,
            **asdict(job),
            "scenario": case["scenario"],
            "grade": result,
            "status": agent_run.subtype,
            "model_calls": agent_run.model_calls,
            "tool_calls": agent_run.tool_calls,
            "tool_errors": agent_run.tool_errors,
            "tools_used": agent_run.tools_used,
            "first_call_prompt_tokens": agent_run.first_call_prompt_tokens,
            "usage": agent_run.usage,
            "model_usage": agent_run.model_usage,
            "cost_usd": agent_run.cost_usd,
            "latency_s": round(time.monotonic() - started, 1),
            "final_answer": agent_run.final_answer,
            "trace": str(trace),
        },
    )


def _done(run_dir: Path) -> set[str]:
    return {
        json.loads(line)["key"]
        for path in run_dir.glob("results-w*.jsonl")
        for line in path.read_text().splitlines()
        if line
    }


def _append(path: Path, row: dict[str, Any]) -> None:
    with path.open("a") as file:
        file.write(json.dumps(row, default=str) + "\n")
