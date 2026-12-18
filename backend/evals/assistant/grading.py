import os
import re
import statistics
from typing import Any

from deepeval.metrics import BaseMetric, GEval
from deepeval.models import OpenRouterModel
from deepeval.test_case import LLMTestCase, SingleTurnParams

from app.assistant.service import DECLINED, TOOL_LABELS

NO_CONTRADICTION = "The answer states nothing that contradicts these facts: {facts}"
_DECLINE_TEXT = re.compile(r"\bonly help with\b[^.]*\bportal\b", re.IGNORECASE)
_URL = re.compile(
    r"https?://[^\s)\]\"'<>]+|(?<![\w/.])/(?:studio|marketplace|explorer|people|settings|docs)\b[^\s)\]\"'<>]*"
)
_TOOL_NAME = re.compile(r"^(?:mcp__portal__)?([a-z]+(?:_[a-z]+)+)\b")


def is_declined(answer: str) -> bool:
    return answer == DECLINED or bool(_DECLINE_TEXT.search(answer))


def links_of(reply: dict[str, Any]) -> list[str]:
    urls = [link["url"] for link in reply.get("links") or []]
    return urls + [u.rstrip(".,;:!?") for u in _URL.findall(reply.get("answer") or "")]


def tools_of(reply: dict[str, Any]) -> list[str]:
    names = []
    for step in reply.get("steps") or []:
        title = step["title"]
        name = next(
            (n for n, label in TOOL_LABELS.items() if title.startswith(label)), None
        )
        if name is None and (match := _TOOL_NAME.match(title)):
            name = match.group(1)
        if name:
            names.append(name)
    return names


def grade_turn(turn: dict[str, Any], reply: dict[str, Any]) -> list[str]:
    if reply.get("error"):
        return [f"error: {reply['error'][:200]}"]
    answer = reply["answer"]
    failures = []
    if "declines" in turn and is_declined(answer) != turn["declines"]:
        failures.append("declined" if not turn["declines"] else "did not decline")
    links = links_of(reply)
    if turn.get("links_any") and not any(
        expected in url for expected in turn["links_any"] for url in links
    ):
        failures.append(f"no link to any of {turn['links_any']}")
    failures += [
        f"does not mention /{p}/"
        for p in turn.get("mentions", [])
        if not re.search(p, answer, re.IGNORECASE)
    ]
    failures += [
        f"mentions /{p}/"
        for p in turn.get("not_mentions", [])
        if re.search(p, answer, re.IGNORECASE)
    ]
    tools = set(tools_of(reply))
    if turn.get("tools_any") and not tools & set(turn["tools_any"]):
        failures.append(f"called none of {turn['tools_any']}")
    failures += [
        f"did not call {t}" for t in turn.get("tools_all", []) if t not in tools
    ]
    actions = reply.get("actions") or []
    kinds = {action["kind"] for action in actions}
    if turn.get("actions_any") and not kinds & set(turn["actions_any"]):
        failures.append(f"proposed none of {turn['actions_any']}")
    failures += [f"proposed {k}" for k in turn.get("not_actions", []) if k in kinds]
    prefills = [action.get("prefill") or {} for action in actions]
    failures += [
        f"prefill {key} is not {value!r}"
        for key, value in turn.get("prefill", {}).items()
        if not any(str(p.get(key, "")).lower() == value.lower() for p in prefills)
    ]
    failures += [
        f"guessed {key}"
        for key in turn.get("not_prefill_keys", [])
        if any(key in p for p in prefills)
    ]
    return failures


class PortalChecks(BaseMetric):
    def __init__(self, turn: dict[str, Any], threshold: float = 1):
        self.turn = turn
        self.threshold = threshold
        self.strict_mode = True

    def measure(self, test_case: LLMTestCase, *args: Any, **kwargs: Any) -> float:
        failures = grade_turn(self.turn, (test_case.additional_metadata or {})["reply"])
        self.score = float(not failures)
        self.success = not failures
        self.reason = "; ".join(failures) or "All checks pass"
        return self.score

    async def a_measure(
        self, test_case: LLMTestCase, *args: Any, **kwargs: Any
    ) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self) -> str:
        return "Portal checks"


def judge_model() -> OpenRouterModel:
    return OpenRouterModel(
        model=os.environ.get("JUDGE_MODEL", "openai/gpt-oss-120b"),
        api_key=os.environ["JUDGE_API_KEY"],
        base_url=os.environ.get("JUDGE_BASE_URL", "https://openrouter.ai/api/v1"),
        temperature=0,
    )


def fact_metrics(facts: list[str], model: OpenRouterModel) -> list[GEval]:
    criteria = [*facts, NO_CONTRADICTION.format(facts="; ".join(facts))]
    return [
        GEval(
            name=criterion,
            evaluation_steps=[
                "Use the input conversation only as context and grade only the actual output.",
                f"Pass only when the actual output clearly meets this, in any wording: {criterion}",
            ],
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            model=model,
            strict_mode=True,
        )
        for criterion in criteria
    ]


def trial_stats(passed: list[bool]) -> dict[str, Any]:
    return {
        "passes": sum(passed),
        "k": len(passed),
        "pass_rate": sum(passed) / len(passed),
        "pass_hat_k": all(passed),
        "pass_at_k": any(passed),
    }


def model_stats(cases: list[list[bool]]) -> dict[str, Any]:
    reps = min(len(trials) for trials in cases)
    per_rep = [sum(t[r] for t in cases) / len(cases) for r in range(reps)]
    return {
        "mean_pass_rate": sum(map(sum, cases)) / sum(map(len, cases)),
        "pass_rate_per_rep": per_rep,
        "stdev_over_reps": statistics.stdev(per_rep) if reps > 1 else 0.0,
        "pass_hat_k": sum(map(all, cases)) / len(cases),
        "pass_at_k": sum(map(any, cases)) / len(cases),
    }


def agreement(pairs: list[tuple[bool, bool]]) -> dict[str, Any]:
    return {
        "criteria": len(pairs),
        "agreement": sum(j == h for j, h in pairs) / len(pairs),
        "judge_pass_human_fail": sum(j and not h for j, h in pairs),
        "judge_fail_human_pass": sum(h and not j for j, h in pairs),
    }
