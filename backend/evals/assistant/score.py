"""Score the assistant on a golden dataset, against a portal with the sample data and OIDC off.

python -m evals.assistant.score [--cases journeys.json] [--models haiku,sonnet] [--reps 3]
                                [--only id,id] [--run name] [--no-judge] [--no-phoenix]
python -m evals.assistant.score --calibrate

Each case is a scripted conversation: the user turns are replayed and the assistant's real
replies fed back. A turn passes when its code checks pass and, if it lists facts, the judge
passes every fact. A case passes when all its turns pass. Each case runs --reps times.

The judge is any OpenAI-compatible endpoint: JUDGE_BASE_URL (default the local Claude shim,
which runs without Portal tools for "tools": []), JUDGE_API_KEY (default the assistant's key when the judge uses the same endpoint) and
JUDGE_MODEL (default sonnet).
For OpenRouter: JUDGE_BASE_URL=https://openrouter.ai/api/v1, JUDGE_MODEL=openai/gpt-oss-120b.
--calibrate runs the judge on the human-labelled answers in labels.json and reports agreement.
Results go to results/<date>-<run>-<model>.json and, unless --no-phoenix, to Phoenix as a
dataset with one experiment per model. Every turn sends session_id, so a trial is one
Phoenix session in the "assistant" project.
"""

import argparse
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from app.settings import settings
from evals.assistant.grading import (
    NO_CONTRADICTION,
    agreement,
    grade_turn,
    links_of,
    model_stats,
    parse_verdict,
    tools_of,
    trial_stats,
)

HERE = Path(__file__).parent
USERS = {
    "alice": "alice.baker@pharma.com",
    "jane": "jane.researcher@pharma.com",
    "john": "john.scientist@pharma.com",
}
JUDGE = """You grade the answer of a help assistant for a data portal against a rubric.
Judge each criterion on its own, as pass or fail: pass only when the final answer clearly meets it,
in any wording. Use the conversation for context, but grade only the final answer.
Reply with JSON only, one verdict per criterion, in order:
{"verdicts": [{"pass": true or false, "reason": "one short sentence"}]}"""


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


def run_trial(
    client: httpx.Client, case: dict[str, Any], model: str, session_id: str, judge: bool
) -> dict[str, Any]:
    messages: list[dict[str, str]] = []
    turns = []
    started = datetime.now(UTC)
    for turn in case["turns"]:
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
        verdicts = None
        if turn.get("facts") and not failures and judge:
            criteria = [*turn["facts"], NO_CONTRADICTION]
            try:
                verdicts = judge_answer(messages, reply["answer"], criteria)
            except (httpx.HTTPError, ValueError, KeyError) as e:
                verdicts = [{"pass": False, "reason": f"judge failed: {e!r}"}] * len(
                    criteria
                )
            failures += [
                f"judge: {c} ({v['reason']})"
                for c, v in zip(criteria, verdicts, strict=True)
                if not v["pass"]
            ]
        turns.append(
            {
                "say": turn["say"],
                "answer": reply["answer"],
                "question_id": reply.get("id"),
                "links": links_of(reply),
                "tools": tools_of(reply),
                "steps": len(reply.get("steps") or []),
                "latency_s": latency,
                "verdicts": verdicts,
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


def judge_answer(
    conversation: list[dict[str, str]], answer: str, criteria: list[str]
) -> list[dict[str, Any]]:
    base_url = os.environ.get("JUDGE_BASE_URL", "http://localhost:8765/v1")
    same_provider = base_url.rstrip("/") == settings.ASSISTANT_BASE_URL.rstrip("/")
    key = os.environ.get(
        "JUDGE_API_KEY",
        (settings.ASSISTANT_API_KEY if same_provider else None) or "local",
    )
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        timeout=300,
        json={
            "model": os.environ.get("JUDGE_MODEL", "sonnet"),
            "temperature": 0,
            "tools": [],
            "messages": [
                {"role": "system", "content": JUDGE},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "conversation": conversation,
                            "final_answer": answer,
                            "criteria": criteria,
                        }
                    ),
                },
            ],
        },
    )
    response.raise_for_status()
    return parse_verdict(
        response.json()["choices"][0]["message"]["content"], len(criteria)
    )


def give_consent(client: httpx.Client, user: str) -> None:
    headers = {"X-User": user}
    status = client.get("/api/v2/assistant", headers=headers).raise_for_status().json()
    client.post(
        "/api/v2/assistant/consent",
        headers=headers,
        json={"recipient": status["recipient"]},
    ).raise_for_status()


def score(args: argparse.Namespace) -> None:
    version, dataset = load_cases(args.cases)
    cases = [c for c in dataset if not args.only or c["id"] in args.only.split(",")]
    stamp = datetime.now(UTC)
    run = args.run or f"{stamp:%H%M}"
    meta = {
        "run": run,
        "dataset": args.cases.stem,
        "dataset_version": version,
        "git_sha": subprocess.run(  # noqa: S603
            ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
            capture_output=True,
            text=True,
        ).stdout.strip(),
        "timestamp": stamp.isoformat(),
        "reps": args.reps,
        "judge": os.environ.get("JUDGE_MODEL", "sonnet") if args.judge else None,
    }
    with httpx.Client(base_url=args.portal, timeout=600) as client:
        for user in {USERS[c["user"]] for c in cases}:
            give_consent(client, user)
        for model in args.models.split(","):
            results = []
            for case in cases:
                trials = [
                    run_trial(
                        client,
                        case,
                        model,
                        f"{run}:{case['id']}:{model}:{rep}",
                        args.judge,
                    )
                    for rep in range(1, args.reps + 1)
                ]
                stats = trial_stats([t["passed"] for t in trials])
                latency = sorted(t["latency_s"] for t in trials)[len(trials) // 2]
                results.append(
                    {
                        "id": case["id"],
                        "tags": case.get("tags", []),
                        **stats,
                        "median_latency_s": latency,
                        "trials": trials,
                    }
                )
                failures = "; ".join(
                    f for t in trials for u in t["turns"] for f in u["failures"]
                )
                print(
                    f"{model:7} {case['id']:24} {stats['passes']}/{stats['k']} "
                    f"pass^k={'Y' if stats['pass_hat_k'] else 'N'} "
                    f"pass@k={'Y' if stats['pass_at_k'] else 'N'} {latency:6.1f}s  "
                    f"{failures[:140]}",
                    flush=True,
                )
            summary = model_stats([[t["passed"] for t in r["trials"]] for r in results])
            out = (
                HERE
                / "results"
                / f"{stamp:%Y-%m-%d}-{run}-{model.replace('/', '_')}.json"
            )
            out.write_text(
                json.dumps(
                    {**meta, "model": model, "summary": summary, "cases": results},
                    indent=2,
                    ensure_ascii=False,
                )
            )
            print(
                f"{model}: mean pass rate {summary['mean_pass_rate']:.0%} "
                f"(sd {summary['stdev_over_reps']:.0%} over {args.reps} reps), "
                f"pass^k {summary['pass_hat_k']:.0%}, pass@k {summary['pass_at_k']:.0%}, "
                f"see {out}"
            )
            if args.phoenix:
                upload(args.phoenix_url, meta, model, dataset, results)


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


def calibrate(_: argparse.Namespace) -> None:
    pairs = []
    for label in json.loads((HERE / "labels.json").read_text()):
        criteria = [*label["facts"], NO_CONTRADICTION]
        verdicts = judge_answer(
            [{"role": "user", "content": label["question"]}], label["answer"], criteria
        )
        for criterion, verdict, human in zip(
            criteria, verdicts, label["human"], strict=True
        ):
            pairs.append((verdict["pass"], human))
            if verdict["pass"] != human:
                print(
                    f"DISAGREE {label['id']}: {criterion} judge={verdict['pass']} "
                    f"human={human} ({verdict['reason']})"
                )
    result = agreement(pairs)
    print(
        f"Judge agrees with the human labels on {result['agreement']:.0%} of "
        f"{result['criteria']} criteria ({result['judge_pass_human_fail']} too lenient, "
        f"{result['judge_fail_human_pass']} too strict)"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--portal", default="http://localhost:5050")
    parser.add_argument("--cases", type=Path, default=HERE / "journeys.json")
    parser.add_argument("--models", default="haiku,sonnet")
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--only")
    parser.add_argument("--run")
    parser.add_argument("--no-judge", dest="judge", action="store_false")
    parser.add_argument("--no-phoenix", dest="phoenix", action="store_false")
    parser.add_argument("--phoenix-url", default="http://localhost:6006")
    parser.add_argument("--calibrate", action="store_true")
    args = parser.parse_args()
    (calibrate if args.calibrate else score)(args)


if __name__ == "__main__":
    main()
