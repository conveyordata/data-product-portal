"""Score the assistant on a golden dataset, against a portal with the sample data and OIDC off.

Run it from backend/ with DeepEval, telemetry off and the judge key in the env:

DEEPEVAL_TELEMETRY_OPT_OUT=YES JUDGE_API_KEY=... deepeval test run evals/assistant \
    [--cases evals/assistant/journeys.json] [--models anthropic/claude-haiku-5.5,openai/gpt-5.4-mini]
    [--reps 3] [--only id,id] [--split dev|holdout] [--run name] [--no-judge] [--no-phoenix]
DEEPEVAL_TELEMETRY_OPT_OUT=YES JUDGE_API_KEY=... python -m evals.assistant.score --calibrate

Each case is a scripted conversation: the user turns are replayed and the assistant's real
replies fed back. One test runs per model, case and rep. Every turn is a DeepEval test case
with the tools it called, graded by the Portal checks metric and, when those pass and the turn
lists facts, one strict GEval per fact plus a no-contradiction criterion. A case passes when
all its turns pass. Cases without a split count as dev.

The judge is any OpenAI-compatible endpoint: JUDGE_BASE_URL (default OpenRouter), JUDGE_API_KEY
and JUDGE_MODEL (default openai/gpt-oss-120b).
--calibrate runs the judge on the human-labelled answers in labels.json and reports agreement.
Results go to results/<date>-<run>-<model>.json and, unless --no-phoenix, to Phoenix as a
dataset with one experiment per model. Every turn sends session_id, so a trial is one
Phoenix session in the "assistant" project. Run without -n: the summary needs one process.
"""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from deepeval import assert_test
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, ToolCall

from evals.assistant.grading import (
    PortalChecks,
    agreement,
    fact_metrics,
    grade_turn,
    judge_model,
    links_of,
    model_stats,
    tools_of,
    trial_stats,
)

HERE = Path(__file__).parent
USERS = {
    "alice": "alice.baker@pharma.com",
    "jane": "jane.researcher@pharma.com",
    "john": "john.scientist@pharma.com",
}


def load_cases(path: Path) -> tuple[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text())
    if isinstance(data, list):
        return "unversioned", [_as_case(case) for case in data]
    return data["version"], data["cases"]


def _as_case(case: dict[str, Any]) -> dict[str, Any]:
    turn = {"say": case["question"], "facts": case["facts"]}
    if case.get("link"):
        turn["links_any"] = [case["link"]]
    return {**case, "turns": [turn], "tags": ["regression"]}


def select_cases(
    cases: list[dict[str, Any]], only: str | None, split: str | None
) -> list[dict[str, Any]]:
    return [
        c
        for c in cases
        if (not only or c["id"] in only.split(","))
        and (not split or c.get("split", "dev") == split)
    ]


def trial_params(cases: list[dict[str, Any]], models: str, reps: int) -> list[Any]:
    return [
        pytest.param(model, case, rep, id=f"{model}:{case['id']}:{rep}")
        for model in models.split(",")
        for case in cases
        for rep in range(1, reps + 1)
    ]


def run_trial(
    client: httpx.Client,
    case: dict[str, Any],
    model: str,
    session_id: str,
    judge: DeepEvalBaseLLM | None,
) -> dict[str, Any]:
    messages: list[dict[str, str]] = []
    turns = []
    started = datetime.now(UTC)
    for number, turn in enumerate(case["turns"], start=1):
        messages.append({"role": "user", "content": turn["say"]})
        clock = time.monotonic()
        response = client.post(
            "/api/v2/assistant",
            headers={"X-User": USERS[case["user"]]},
            json={
                "messages": messages,
                "page": case.get("page", "/"),
                "model": model,
                "session_id": session_id,
            },
        )
        latency = round(time.monotonic() - clock, 1)
        reply = (
            {"answer": "", "error": f"{response.status_code} {response.text}"}
            if response.is_error
            else response.json()
        )
        failures = grade_turn(turn, reply)
        metrics: list[Any] = [PortalChecks(turn)]
        if turn.get("facts") and not failures and judge:
            metrics += fact_metrics(turn["facts"], judge)
        try:
            assert_test(
                LLMTestCase(
                    name=f"{session_id}:{number}",
                    input="\n\n".join(f"{m['role']}: {m['content']}" for m in messages),
                    actual_output=reply["answer"] or "(no answer)",
                    tools_called=[ToolCall(name=name) for name in tools_of(reply)],
                    additional_metadata={"reply": reply},
                ),
                metrics,
            )
        except Exception as e:  # noqa: BLE001
            failures = failures or [f"judge: {e}"]
        turns.append(
            {
                "say": turn["say"],
                "answer": reply["answer"],
                "question_id": reply.get("id"),
                "links": links_of(reply),
                "tools": tools_of(reply),
                "steps": len(reply.get("steps") or []),
                "latency_s": latency,
                "failures": failures,
            }
        )
        if reply.get("error"):
            break
        messages.append({"role": "assistant", "content": reply["answer"]})
    return {
        "session_id": session_id,
        "passed": len(turns) == len(case["turns"])
        and not any(t["failures"] for t in turns),
        "latency_s": round(sum(t["latency_s"] for t in turns), 1),
        "start_time": started.isoformat(),
        "end_time": datetime.now(UTC).isoformat(),
        "turns": turns,
    }


def give_consent(client: httpx.Client, user: str) -> None:
    headers = {"X-User": user}
    status = client.get("/api/v2/assistant", headers=headers).raise_for_status().json()
    client.post(
        "/api/v2/assistant/consent",
        headers=headers,
        json={"recipient": status["recipient"]},
    ).raise_for_status()


def report(
    meta: dict[str, Any],
    model: str,
    cases: list[dict[str, Any]],
    trials: dict[str, list[dict[str, Any]]],
    phoenix_url: str | None,
) -> None:
    results = []
    for case in cases:
        if case["id"] not in trials:
            continue
        runs = trials[case["id"]]
        stats = trial_stats([t["passed"] for t in runs])
        latency = sorted(t["latency_s"] for t in runs)[len(runs) // 2]
        results.append(
            {
                "id": case["id"],
                "tags": case.get("tags", []),
                **stats,
                "median_latency_s": latency,
                "trials": runs,
            }
        )
    summary = model_stats([[t["passed"] for t in r["trials"]] for r in results])
    stamp = datetime.fromisoformat(meta["timestamp"])
    out = (
        HERE
        / "results"
        / f"{stamp:%Y-%m-%d}-{meta['run']}-{model.replace('/', '_')}.json"
    )
    out.write_text(
        json.dumps(
            {**meta, "model": model, "summary": summary, "cases": results},
            indent=2,
            ensure_ascii=False,
        )
    )
    print(
        f"\n{model}: mean pass rate {summary['mean_pass_rate']:.0%} "
        f"(sd {summary['stdev_over_reps']:.0%} over {meta['reps']} reps), "
        f"pass^k {summary['pass_hat_k']:.0%}, pass@k {summary['pass_at_k']:.0%}, "
        f"see {out}"
    )
    if phoenix_url:
        upload(phoenix_url, meta, model, cases, results)


def upload(
    phoenix: str,
    meta: dict[str, Any],
    model: str,
    dataset: list[dict[str, Any]],
    results: list[dict[str, Any]],
) -> None:
    try:
        with httpx.Client(base_url=phoenix, timeout=60) as client:
            dataset_id = _dataset_id(client, meta, dataset)
            examples = {
                e["input"]["id"]: e["id"]
                for e in client.get(f"/v1/datasets/{dataset_id}/examples")
                .raise_for_status()
                .json()["data"]["examples"]
            }
            experiment = (
                client.post(
                    f"/v1/datasets/{dataset_id}/experiments",
                    json={
                        "name": f"{meta['run']}-{model}",
                        "metadata": {**meta, "model": model},
                        "repetitions": meta["reps"],
                    },
                )
                .raise_for_status()
                .json()["data"]
            )
            for result in results:
                for rep, trial in enumerate(result["trials"], start=1):
                    times = {
                        "start_time": trial["start_time"],
                        "end_time": trial["end_time"],
                    }
                    run = (
                        client.post(
                            f"/v1/experiments/{experiment['id']}/runs",
                            json={
                                "dataset_example_id": examples[result["id"]],
                                "repetition_number": rep,
                                "output": {
                                    "session_id": trial["session_id"],
                                    "answers": [t["answer"] for t in trial["turns"]],
                                },
                                **times,
                            },
                        )
                        .raise_for_status()
                        .json()["data"]
                    )
                    failures = [f for t in trial["turns"] for f in t["failures"]]
                    client.post(
                        "/v1/experiment_evaluations",
                        json={
                            "experiment_run_id": run["id"],
                            "name": "passed",
                            "annotator_kind": "CODE",
                            "result": {
                                "label": "pass" if trial["passed"] else "fail",
                                "score": float(trial["passed"]),
                                "explanation": "; ".join(failures)[:1000] or None,
                            },
                            **times,
                        },
                    ).raise_for_status()
        print(f"Phoenix: experiment {experiment['name']} on dataset {dataset_id}")
    except httpx.HTTPError as e:
        print(f"Phoenix upload failed, the JSON results are complete: {e!r}")


def _dataset_id(
    client: httpx.Client, meta: dict[str, Any], cases: list[dict[str, Any]]
) -> str:
    name = f"assistant-{meta['dataset']}-v{meta['dataset_version']}"
    found = client.get("/v1/datasets", params={"name": name}).raise_for_status()
    if found.json()["data"]:
        return found.json()["data"][0]["id"]
    return (
        client.post(
            "/v1/datasets/upload",
            params={"sync": True},
            json={
                "action": "create",
                "name": name,
                "inputs": [
                    {
                        "id": c["id"],
                        "user": c["user"],
                        "page": c.get("page", "/"),
                        "turns": [t["say"] for t in c["turns"]],
                    }
                    for c in cases
                ],
                "outputs": [{"turns": c["turns"]} for c in cases],
                "metadata": [
                    {k: c.get(k) for k in ("persona", "journey", "tags")} for c in cases
                ],
            },
        )
        .raise_for_status()
        .json()["data"]["dataset_id"]
    )


def calibrate() -> None:
    judge = judge_model()
    pairs = []
    for label in json.loads((HERE / "labels.json").read_text()):
        test_case = LLMTestCase(
            input=f"user: {label['question']}", actual_output=label["answer"]
        )
        metrics = fact_metrics(label["facts"], judge)
        for metric in metrics:
            metric.measure(test_case)
        for metric, human in zip(metrics, label["human"], strict=True):
            pairs.append((bool(metric.success), human))
            if metric.success != human:
                print(
                    f"DISAGREE {label['id']}: {metric.name} judge={metric.success} "
                    f"human={human} ({metric.reason})"
                )
    result = agreement(pairs)
    print(
        f"Judge agrees with the human labels on {result['agreement']:.0%} of "
        f"{result['criteria']} criteria ({result['judge_pass_human_fail']} too lenient, "
        f"{result['judge_fail_human_pass']} too strict)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        epilog="Run the eval itself with: deepeval test run evals/assistant"
    )
    parser.add_argument("--calibrate", action="store_true", required=True)
    parser.parse_args()
    calibrate()


if __name__ == "__main__":
    main()
