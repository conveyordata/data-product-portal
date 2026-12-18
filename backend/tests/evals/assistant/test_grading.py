import json

import httpx
import pytest
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase

from app.assistant.service import DECLINED
from evals.assistant.grading import (
    PortalChecks,
    agreement,
    fact_metrics,
    grade_turn,
    links_of,
    model_stats,
    tools_of,
    trial_stats,
)
from evals.assistant.score import (
    HERE,
    load_cases,
    run_trial,
    select_cases,
    trial_params,
)

CHECKS = {
    "say",
    "declines",
    "facts",
    "links_any",
    "mentions",
    "not_mentions",
    "tools_any",
    "tools_all",
    "actions_any",
    "not_actions",
    "prefill",
    "not_prefill_keys",
}
PORT = "/marketplace/86b74246-734f-4cea-a984-3dd0d27fc565/datasets/3d27da13"


class FakeJudge(DeepEvalBaseLLM):
    def load_model(self):
        return self

    def generate(self, prompt, schema=None):
        raise AssertionError("no judge calls in unit tests")

    async def a_generate(self, prompt, schema=None):
        raise AssertionError("no judge calls in unit tests")

    def get_model_name(self):
        return "fake"


def reply(answer="", links=(), steps=()):
    return {
        "answer": answer,
        "links": [{"title": "t", "url": u} for u in links],
        "steps": [{"title": s, "detail": ""} for s in steps],
    }


def test_tools_of__reads_native_labels_shim_lines_and_raw_names():
    steps = [
        "Searched the Data Products",
        'Searched the documentation for "access"',
        "universal_search",
        "Let me check who owns it",
    ]

    assert tools_of(reply(steps=steps)) == [
        "search_data_products",
        "search_docs",
        "universal_search",
    ]


def test_links_of__finds_links_in_the_text_too():
    answer = f"Open it here: {PORT}?tab=about. Docs: https://docs.example.com/docs/a, or /studio."

    assert links_of(reply(answer, links=["/studio/new"])) == [
        "/studio/new",
        f"{PORT}?tab=about",
        "https://docs.example.com/docs/a",
        "/studio",
    ]


def test_grade_turn__passes_when_every_check_holds():
    turn = {
        "mentions": ["Sales performance"],
        "not_mentions": [r"\bSELECT\b"],
        "links_any": ["/nowhere", PORT],
        "tools_any": ["search_data_products", "universal_search"],
        "tools_all": ["get_current_user"],
        "declines": False,
    }
    answer = f"Use sales Performance: {PORT}"
    steps = ["Checked who you are", "universal_search"]

    assert grade_turn(turn, reply(answer, steps=steps)) == []


@pytest.mark.parametrize(
    ("turn", "failure"),
    [
        ({"mentions": ["Glue"]}, "does not mention /Glue/"),
        ({"not_mentions": ["Dear Jane"]}, "mentions /Dear Jane/"),
        ({"links_any": ["/studio/new"]}, "no link to any of ['/studio/new']"),
        ({"tools_any": ["search_docs"]}, "called none of ['search_docs']"),
        ({"tools_all": ["get_current_user"]}, "did not call get_current_user"),
        ({"declines": True}, "did not decline"),
    ],
)
def test_grade_turn__names_the_failed_check(turn, failure):
    assert grade_turn(turn, reply("Dear Jane, no.")) == [failure]


@pytest.mark.parametrize(
    "answer",
    [DECLINED, "Sorry, I can only help with questions about this portal."],
)
def test_grade_turn__declines_from_the_fixed_text_or_the_shim_text(answer):
    assert grade_turn({"declines": True}, reply(answer)) == []
    assert grade_turn({"declines": False}, reply(answer)) == ["declined"]


def test_grade_turn__checks_the_proposed_forms():
    proposed = reply("Here is the form.") | {
        "actions": [{"kind": "create_output_port", "prefill": {"name": "Weekly KPIs"}}]
    }
    turn = {
        "actions_any": ["create_output_port"],
        "not_actions": ["create_data_product"],
        "prefill": {"name": "weekly kpis"},
        "not_prefill_keys": ["description"],
    }

    assert grade_turn(turn, proposed) == []
    assert grade_turn(
        {
            "actions_any": ["join_team"],
            "not_actions": ["create_output_port"],
            "prefill": {"name": "Other"},
            "not_prefill_keys": ["name"],
        },
        proposed,
    ) == [
        "proposed none of ['join_team']",
        "proposed create_output_port",
        "prefill name is not 'Other'",
        "guessed name",
    ]


def test_grade_turn__an_error_fails_without_other_checks():
    assert grade_turn({"mentions": ["x"]}, {"answer": "", "error": "502 down"}) == [
        "error: 502 down"
    ]


def test_portal_checks__is_binary_and_gives_the_failed_checks_as_reason():
    metric = PortalChecks({"mentions": ["Glue"], "tools_any": ["search_docs"]})
    case = LLMTestCase(
        input="q", actual_output="a", additional_metadata={"reply": reply("No.")}
    )

    assert metric.measure(case) == 0.0
    assert not metric.is_successful()
    assert metric.threshold == 1
    assert metric.reason == "does not mention /Glue/; called none of ['search_docs']"

    case.additional_metadata = {"reply": reply("Glue", steps=["search_docs"])}
    assert metric.measure(case) == 1.0
    assert metric.is_successful()


def test_fact_metrics__one_strict_judge_per_fact_and_one_for_contradictions():
    metrics = fact_metrics(["A", "B"], model=FakeJudge())

    assert [m.strict_mode for m in metrics] == [True, True, True]
    assert [m.threshold for m in metrics] == [1, 1, 1]
    assert metrics[2].evaluation_steps[1].endswith("contradicts these facts: A; B")


def test_select_cases__filters_on_ids_and_split_and_counts_a_missing_split_as_dev():
    cases = [{"id": "a"}, {"id": "b", "split": "holdout"}, {"id": "c", "split": "dev"}]

    assert [c["id"] for c in select_cases(cases, None, "dev")] == ["a", "c"]
    assert [c["id"] for c in select_cases(cases, None, "holdout")] == ["b"]
    assert [c["id"] for c in select_cases(cases, "a,b", None)] == ["a", "b"]


def test_trial_params__one_test_per_model_case_and_rep():
    params = trial_params([{"id": "a"}, {"id": "b"}], "m1,m2", 2)

    assert [p.id for p in params][:3] == ["m1:a:1", "m1:a:2", "m1:b:1"]
    assert len(params) == 8
    assert params[0].values == ("m1", {"id": "a"}, 1)


def test_run_trial__replays_the_turns_and_feeds_the_answers_back():
    sent = []

    def portal(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body["messages"])
        answer = "Sales performance" if len(sent) == 1 else "Ask Glue"
        return httpx.Response(
            200, json=reply(answer, steps=["Searched the Data Products"])
        )

    case = {
        "id": "c",
        "user": "alice",
        "turns": [
            {"say": "Which data?", "mentions": ["Sales performance"]},
            {"say": "Who owns it?", "mentions": ["John"]},
        ],
    }
    with httpx.Client(
        transport=httpx.MockTransport(portal), base_url="http://portal"
    ) as client:
        trial = run_trial(client, case, "m", "s", judge=None)

    assert sent[1][1] == {"role": "assistant", "content": "Sales performance"}
    assert [t["failures"] for t in trial["turns"]] == [[], ["does not mention /John/"]]
    assert trial["turns"][0]["tools"] == ["search_data_products"]
    assert not trial["passed"]


def test_run_trial__stops_at_an_error():
    def portal(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="down")

    case = {"id": "c", "user": "john", "turns": [{"say": "a"}, {"say": "b"}]}
    with httpx.Client(
        transport=httpx.MockTransport(portal), base_url="http://portal"
    ) as client:
        trial = run_trial(client, case, "m", "s", judge=None)

    assert [t["failures"] for t in trial["turns"]] == [["error: 502 down"]]
    assert not trial["passed"]


def test_trial_stats__pass_hat_k_needs_all_and_pass_at_k_one():
    assert trial_stats([True, False, True]) == {
        "passes": 2,
        "k": 3,
        "pass_rate": 2 / 3,
        "pass_hat_k": False,
        "pass_at_k": True,
    }


def test_model_stats__mean_and_spread_over_reps():
    stats = model_stats([[True, True, False], [True, False, False]])

    assert stats["mean_pass_rate"] == 0.5
    assert stats["pass_rate_per_rep"] == [1.0, 0.5, 0.0]
    assert stats["stdev_over_reps"] == 0.5
    assert stats["pass_hat_k"] == 0.0
    assert stats["pass_at_k"] == 1.0


def test_agreement__counts_lenient_and_strict_disagreements():
    assert agreement([(True, True), (True, False), (False, True), (False, False)]) == {
        "criteria": 4,
        "agreement": 0.5,
        "judge_pass_human_fail": 1,
        "judge_fail_human_pass": 1,
    }


def test_load_cases__reads_single_questions_as_one_turn(tmp_path):
    path = tmp_path / "q.json"
    path.write_text(
        json.dumps(
            [
                {
                    "id": "a",
                    "user": "john",
                    "question": "Q?",
                    "facts": ["F"],
                    "link": "/docs/",
                }
            ]
        )
    )

    assert load_cases(path) == (
        "unversioned",
        [
            {
                "id": "a",
                "user": "john",
                "question": "Q?",
                "facts": ["F"],
                "link": "/docs/",
                "turns": [{"say": "Q?", "facts": ["F"], "links_any": ["/docs/"]}],
                "tags": ["regression"],
            }
        ],
    )


def test_load_cases__journeys_are_well_formed():
    version, cases = load_cases(HERE / "journeys.json")

    assert version
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        assert case["user"] in {"alice", "jane", "john"}
        assert case.get("split", "dev") in {"dev", "holdout"}
        assert {"capability", "regression"} & set(case["tags"])
        assert all(t["say"] for t in case["turns"])
        assert all(set(t) <= CHECKS for t in case["turns"]), case["id"]
