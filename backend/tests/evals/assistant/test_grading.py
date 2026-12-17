import json

import pytest

from app.assistant.service import DECLINED
from evals.assistant.grading import (
    agreement,
    grade_turn,
    links_of,
    model_stats,
    parse_verdict,
    tools_of,
    trial_stats,
)
from evals.assistant.score import HERE, load_cases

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


def test_parse_verdict__takes_the_json_out_of_the_text():
    content = 'Here: {"verdicts": [{"pass": true, "reason": "ok"}, {"pass": false, "reason": "no"}]}'

    assert [v["pass"] for v in parse_verdict(content, 2)] == [True, False]


@pytest.mark.parametrize(
    "content",
    [
        "no json",
        '{"verdicts": [{"pass": true}]}',
        '{"verdicts": [{"pass": "yes"}, {"pass": true}]}',
    ],
)
def test_parse_verdict__refuses_an_incomplete_verdict(content):
    with pytest.raises(ValueError, match="judge"):
        parse_verdict(content, 2)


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
        assert {"capability", "regression"} & set(case["tags"])
        assert all(t["say"] for t in case["turns"])
        assert all(set(t) <= CHECKS for t in case["turns"]), case["id"]
