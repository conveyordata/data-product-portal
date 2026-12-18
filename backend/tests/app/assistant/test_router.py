import asyncio
import json
from datetime import timedelta
from unittest.mock import ANY
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select, update

from app.assistant import service
from app.assistant.enums import AssistantOutcome
from app.assistant.model import AssistantConsent, AssistantQuestion
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.data_products.model import DataProduct, DataProductVisibility
from app.settings import settings
from app.shared.model import naive_utc_now
from tests.factories import (
    AssistantChatFactory,
    DataProductFactory,
    ExplorationFactory,
    GlobalRoleAssignmentFactory,
    LifecycleFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/assistant"
QUESTION = {"messages": [{"role": "user", "content": "What do I have here?"}]}
RECIPIENT = "model (model.example)"


def consent(client, headers=None, recipient=RECIPIENT):
    return client.post(
        f"{ENDPOINT}/consent", json={"recipient": recipient}, headers=headers
    )


def ask(client, headers=None):
    assert consent(client, headers).status_code == 200
    return client.post(ENDPOINT, json=QUESTION, headers=headers)


def tool_call(name: str, **arguments):
    return {
        "role": "assistant",
        "tool_calls": [
            {
                "id": f"call_{name}",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }


@pytest.fixture
def model(monkeypatch):
    """Replies with the scripted messages and records the conversation it was sent."""
    monkeypatch.setattr(settings, "ASSISTANT_API_KEY", "key")
    monkeypatch.setattr(settings, "ASSISTANT_MODEL", "model")
    monkeypatch.setattr(settings, "ASSISTANT_MODELS", [])
    monkeypatch.setattr(settings, "ASSISTANT_BASE_URL", "https://model.example/v1")
    replies: list[dict] = []
    conversation: list[dict] = []

    async def complete(
        client,
        model,
        messages,
        tools,
        must_answer,
        on_reasoning=None,
        on_context=None,
        on_step=None,
        on_answer=None,
    ):
        conversation[:] = messages
        reply = replies.pop(0)
        for call in reply.get("tool_calls") or []:
            if on_answer and call["function"]["name"] == "answer":
                await on_answer(json.loads(call["function"]["arguments"])["answer"])
        return reply, {"prompt_tokens": 10, "completion_tokens": 2}

    monkeypatch.setattr(service, "_complete", complete)
    return replies, conversation


def tool_results(conversation) -> str:
    return "".join(m["content"] for m in conversation if m["role"] == "tool")


def test_ask_assistant__not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_API_KEY", None)
    assert client.post(ENDPOINT, json=QUESTION).status_code == 503


def test_ask_assistant__looks_up_what_the_requesting_user_has(client, model):
    replies, conversation = model
    user = UserFactory(external_id="alice")
    mine = ExplorationFactory(owner=user, name="Mine")
    other = ExplorationFactory(name="Not mine")
    replies += [
        tool_call("get_current_user"),
        tool_call(
            "answer",
            answer="You own Mine.",
            links=[
                {"title": "Mine", "url": f"/studio/exploration/{mine.id}"},
                {"title": "Guessed", "url": f"/studio/exploration/{other.id}"},
            ],
        ),
    ]

    response = ask(client, {"X-User": "alice"})

    assert response.status_code == 200, response.text
    body = response.json()
    step = body.pop("steps")[-1]
    assert body == {
        "id": body["id"],
        "answer": "You own Mine.",
        "links": [{"title": "Mine", "url": f"/studio/exploration/{mine.id}"}],
        "actions": [],
    }
    assert step["title"] == "Checked who you are"
    assert "Explorations: Mine" in step["detail"]
    assert str(mine.id) in tool_results(conversation)
    assert str(other.id) not in tool_results(conversation)


def test_ask_assistant__hides_data_products_the_user_cannot_see(client, model):
    replies, conversation = model
    UserFactory(external_id="alice")
    hidden = DataProductFactory(name="Secret", visibility=DataProductVisibility.HIDDEN)
    replies += [
        tool_call("get_marketplace_overview"),
        tool_call("get_data_product_details", data_product_id=str(hidden.id)),
        tool_call("answer", answer="I can't find it.", links=[]),
    ]

    response = ask(client, {"X-User": "alice"})

    assert response.status_code == 200, response.text
    assert "Secret" not in tool_results(conversation)


def test_ask_assistant__finds_output_ports_by_name(client, model):
    replies, conversation = model
    UserFactory(external_id="alice")
    OutputPortFactory(name="Sales performance")
    replies += [
        tool_call("search_output_ports", query="Sales performance"),
        tool_call("answer", answer="Found it.", links=[]),
    ]

    assert ask(client, {"X-User": "alice"}).status_code == 200
    assert '"name": "Sales performance"' in tool_results(conversation)


def test_ask_assistant__refuses_tools_outside_the_read_only_list(client, model):
    replies, conversation = model
    replies += [
        tool_call("universal_search", query="x"),
        tool_call("answer", answer="No.", links=[]),
    ]

    assert ask(client).status_code == 200
    assert "Invalid call to 'universal_search'" in tool_results(conversation)


def test_ask_assistant__declines_with_a_fixed_text(client, model):
    replies, _ = model
    replies.append(tool_call("decline", answer="Canberra"))

    response = ask(client)

    assert response.status_code == 200, response.text
    assert response.json()["answer"] == service.DECLINED
    assert response.json()["links"] == []


def test_ask_assistant__stops_when_the_model_never_answers(client, session, model):
    replies, _ = model
    replies += [tool_call("get_environments")] * service.MAX_STEPS
    assert ask(client).status_code == 502
    assert recorded(session).outcome == AssistantOutcome.NO_ANSWER


def recorded(session) -> AssistantQuestion:
    session.expire_all()
    return session.scalars(select(AssistantQuestion)).one()


def test_get_assistant_status__not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_API_KEY", None)
    assert client.get(ENDPOINT).json() == {
        "configured": False,
        "recipient": None,
        "consent_given": False,
        "models": [],
    }


def test_get_assistant_status__asks_again_when_the_model_changes(
    client, model, monkeypatch
):
    assert client.get(ENDPOINT).json() == {
        "configured": True,
        "recipient": RECIPIENT,
        "consent_given": False,
        "models": ["model"],
    }

    assert consent(client).status_code == 200
    assert client.get(ENDPOINT).json()["consent_given"] is True

    monkeypatch.setattr(settings, "ASSISTANT_MODEL", "other")
    assert client.get(ENDPOINT).json() == {
        "configured": True,
        "recipient": "other (model.example)",
        "consent_given": False,
        "models": ["other"],
    }


def test_give_assistant_consent__is_per_user_and_can_be_repeated(
    client, session, model
):
    alice = UserFactory(external_id="alice")
    UserFactory(external_id="bob")

    for _ in range(2):
        assert consent(client, {"X-User": "alice"}).status_code == 200

    assert [c.user_id for c in session.scalars(select(AssistantConsent))] == [alice.id]
    bob = client.get(ENDPOINT, headers={"X-User": "bob"})
    assert bob.json()["consent_given"] is False


def test_give_assistant_consent__refuses_another_recipient(client, session, model):
    assert consent(client, recipient="other (model.example)").status_code == 409
    assert session.scalars(select(AssistantConsent)).all() == []


def test_give_assistant_consent__not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_API_KEY", None)
    assert consent(client).status_code == 503


def test_ask_assistant__sends_nothing_without_consent(client, session, model):
    _, conversation = model

    assert client.post(ENDPOINT, json=QUESTION).status_code == 403

    assert conversation == []
    assert session.scalars(select(AssistantQuestion)).all() == []


def test_ask_assistant__limits_the_questions_per_hour(
    client, session, model, monkeypatch
):
    monkeypatch.setattr(settings, "ASSISTANT_QUESTIONS_PER_HOUR", 2)
    UserFactory(external_id="alice")
    UserFactory(external_id="bob")
    replies, _ = model
    replies += [tool_call("decline")] * 4

    statuses = [ask(client, {"X-User": "alice"}).status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    assert ask(client, {"X-User": "bob"}).status_code == 200

    session.execute(
        update(AssistantQuestion).values(asked_at=naive_utc_now() - timedelta(hours=1))
    )
    session.commit()  # noqa: allow-commit
    assert ask(client, {"X-User": "alice"}).status_code == 200


def test_ask_assistant__records_usage_without_the_question(client, session, model):
    user = UserFactory(external_id="alice")
    replies, _ = model
    replies += [
        tool_call("get_environments"),
        tool_call("answer", answer="Two.", links=[]),
    ]

    response = ask(client, {"X-User": "alice"})

    question = recorded(session)
    assert question.id == UUID(response.json()["id"])
    assert question.user_id == user.id
    assert question.model == "model"
    assert question.outcome == AssistantOutcome.ANSWERED
    assert (question.steps, question.input_tokens, question.output_tokens) == (2, 20, 4)
    assert question.duration_ms >= 0
    assert "content" not in AssistantQuestion.__table__.c


def test_ask_assistant__stops_at_the_deadline(client, session, model, monkeypatch):
    async def never(*args, **kwargs):
        await asyncio.sleep(60)

    monkeypatch.setattr(service, "_complete", never)
    monkeypatch.setattr(settings, "ASSISTANT_TIMEOUT_SECONDS", 0.1)

    assert ask(client).status_code == 504
    assert recorded(session).outcome == AssistantOutcome.TIMED_OUT


def test_ask_assistant__provider_fails(client, session, model, monkeypatch):
    async def fail(*args, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(service, "_complete", fail)

    assert ask(client).status_code == 502
    assert recorded(session).outcome == AssistantOutcome.FAILED


def test_ask_assistant__holds_no_transaction_while_the_model_answers(
    client, model, monkeypatch
):
    open_transactions = []

    async def complete(*args, **kwargs):
        open_transactions.append(sessions[-1].in_transaction())
        return tool_call("decline"), {}

    sessions = []
    start = service.AssistantService._start_question

    def start_question(self, user_id, model):
        sessions.append(self.db)
        return start(self, user_id, model)

    monkeypatch.setattr(service, "_complete", complete)
    monkeypatch.setattr(service.AssistantService, "_start_question", start_question)

    assert ask(client).status_code == 200
    assert open_transactions == [False]


def test_rate_assistant_answer__only_your_own(client, session, model):
    UserFactory(external_id="alice")
    UserFactory(external_id="bob")
    replies, _ = model
    replies.append(tool_call("answer", answer="Yes.", links=[]))
    question_id = ask(client, {"X-User": "alice"}).json()["id"]

    def rate(user: str, id: str, helpful: bool) -> int:
        return client.put(
            f"{ENDPOINT}/questions/{id}/rating",
            json={"helpful": helpful},
            headers={"X-User": user},
        ).status_code

    assert rate("bob", question_id, True) == 404
    assert rate("alice", str(uuid4()), True) == 404
    assert recorded(session).helpful is None

    assert rate("alice", question_id, True) == 200
    assert rate("alice", question_id, False) == 200
    assert recorded(session).helpful is False


@pytest.mark.parametrize(
    ("url", "known"),
    [
        (f"{settings.DOCS_URL}/concepts/explorations", True),
        (f"{settings.DOCS_URL}/made-up", False),
        ("/studio?tab=my-requests", True),
        ("/studio/0df9f181-dc2f-4c76-80f7-d65842c9a4a4?tab=inputs", True),
        ("/studio/544d7f02-2a95-4bff-8d78-0147f8597b60", False),
        ("/unknown", False),
        ("//evil.example/studio/0df9f181-dc2f-4c76-80f7-d65842c9a4a4", False),
        ("https://evil.example", False),
        ("javascript:alert(1)", False),
    ],
)
def test_is_known_url(url, known):
    seen = (
        f'{{"url": "{settings.DOCS_URL}/concepts/explorations", '
        '"id": "0df9f181-dc2f-4c76-80f7-d65842c9a4a4"}'
    )
    assert service._is_known_url(url, seen) is known


def test_ask_assistant__does_not_write(client, session, model):
    replies, _ = model
    UserFactory(external_id="alice")
    LifecycleFactory(is_default=True)
    data_product = DataProductFactory(lifecycle=None)
    replies += [
        tool_call("search_data_products"),
        tool_call("answer", answer="Here they are.", links=[]),
    ]

    response = ask(client, {"X-User": "alice"})

    assert response.status_code == 200, response.text
    lifecycle_id = session.scalar(
        select(DataProduct.lifecycle_id).where(DataProduct.id == data_product.id)
    )
    assert lifecycle_id is None


@pytest.mark.parametrize("status_code", [200, 403])
def test_complete__error_leaves_out_what_the_provider_echoes(status_code):
    body = {"error": {"message": "Flagged", "metadata": {"flagged_input": "secret"}}}

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(status_code, json=body)
            ),
        ) as client:
            await service._complete(client, "m", [], [], must_answer=False)

    with pytest.raises(httpx.HTTPError, match="Flagged") as error:
        asyncio.run(complete())
    assert "secret" not in str(error.value)


@pytest.mark.parametrize(
    "message",
    [
        "Thinking may not be enabled when tool_choice forces tool use",
        "Unrecognized request argument supplied: reasoning_effort",
    ],
)
def test_complete__recognises_how_providers_refuse_an_option(monkeypatch, message):
    monkeypatch.setattr(settings, "ASSISTANT_REASONING_EFFORT", "low")
    monkeypatch.setattr(service, "_REJECTED", {})
    replies = iter(
        [
            httpx.Response(400, json={"error": {"message": message}}),
            httpx.Response(200, json={"choices": [{"message": {"content": "Hi"}}]}),
        ]
    )

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model",
            transport=httpx.MockTransport(lambda request: next(replies)),
        ) as client:
            return await service._complete(client, "m", [], [], must_answer=False)

    assert asyncio.run(complete())[0] == {"content": "Hi"}
    assert service._REJECTED["m"]


@pytest.mark.parametrize("effort", [None, "", "none"])
def test_complete__sends_the_reasoning_effort_only_when_set(monkeypatch, effort):
    monkeypatch.setattr(settings, "ASSISTANT_REASONING_EFFORT", effort)
    sent = {}

    def reply(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Hi"}}],
                "usage": {"prompt_tokens": 3},
            },
        )

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model", transport=httpx.MockTransport(reply)
        ) as client:
            return await service._complete(client, "m", [], [], must_answer=False)

    assert asyncio.run(complete()) == ({"content": "Hi"}, {"prompt_tokens": 3})
    assert sent.get("reasoning_effort") == (effort or None)


def test_complete__drops_the_options_a_model_rejects(monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_REASONING_EFFORT", "none")
    monkeypatch.setattr(service, "_REJECTED", {})
    sent = []

    def reply(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        if body.get("tool_choice") != "auto":
            raw = '{"error":{"message":"tool_choice: type \\"any\\" is not supported"}}'
            return httpx.Response(
                400,
                json={
                    "error": {
                        "message": "Provider returned error",
                        "metadata": {"raw": raw},
                    }
                },
            )
        if "reasoning_effort" in body:
            return httpx.Response(
                400, json={"error": {"message": "Reasoning is mandatory"}}
            )
        return httpx.Response(200, json={"choices": [{"message": {"content": "Hi"}}]})

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model", transport=httpx.MockTransport(reply)
        ) as client:
            first = await service._complete(client, "m", [], tools, must_answer=False)
            calls = len(sent)
            second = await service._complete(client, "m", [], tools, must_answer=True)
            return first, calls, second

    tools = [
        {"type": "function", "function": {"name": name}}
        for name in ("search_docs", "answer", "decline")
    ]
    first, calls, second = asyncio.run(complete())
    assert first[0] == second[0] == {"content": "Hi"}
    assert calls == 3
    assert len(sent) == 4
    assert sent[-1]["tools"] == tools
    assert sent[-1]["messages"][-1]["content"] == "Answer now with the answer tool."


def test_complete__keeps_reasoning_after_an_unrelated_error(monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_REASONING_EFFORT", "low")
    monkeypatch.setattr(service, "_REJECTED", {})

    def reply(request: httpx.Request) -> httpx.Response:
        message = "maximum context length exceeded, including reasoning tokens"
        return httpx.Response(400, json={"error": {"message": message}})

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model", transport=httpx.MockTransport(reply)
        ) as client:
            await service._complete(client, "m", [], [], must_answer=False)

    with pytest.raises(httpx.HTTPError):
        asyncio.run(complete())
    assert service._REJECTED["m"] == set()


@pytest.fixture
def two_models(model, monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_MODELS", ["haiku", "sonnet"])
    sent: list[str] = []
    scripted = service._complete

    async def complete(
        client,
        chosen,
        messages,
        tools,
        must_answer,
        on_reasoning=None,
        on_context=None,
        on_step=None,
        on_answer=None,
    ):
        sent.append(chosen)
        return await scripted(client, chosen, messages, tools, must_answer)

    monkeypatch.setattr(service, "_complete", complete)
    return model[0], sent


def test_get_assistant_status__lists_the_models(client, two_models):
    response = client.get(ENDPOINT)

    assert response.json()["models"] == ["haiku", "sonnet"]
    assert response.json()["recipient"] == "haiku, sonnet (model.example)"


def test_ask_assistant__uses_the_chosen_model(client, two_models):
    replies, sent = two_models
    replies.append(tool_call("answer", answer="Hi.", links=[]))
    assert consent(client, recipient="haiku, sonnet (model.example)").status_code == 200

    response = client.post(ENDPOINT, json={**QUESTION, "model": "sonnet"})

    assert response.status_code == 200, response.text
    assert sent == ["sonnet"]


def test_ask_assistant__rejects_a_model_the_portal_does_not_offer(client, two_models):
    _, sent = two_models
    assert consent(client, recipient="haiku, sonnet (model.example)").status_code == 200

    response = client.post(ENDPOINT, json={**QUESTION, "model": "opus"})

    assert response.status_code == 400
    assert sent == []


def test_complete__reads_a_streamed_reply_and_passes_on_the_reasoning():
    chunks = [
        {"choices": [{"delta": {"reasoning": "Look "}}]},
        {"choices": [{"delta": {"reasoning": "it up."}}]},
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "c1",
                                "function": {
                                    "name": "search_docs",
                                    "arguments": '{"query":',
                                },
                            }
                        ]
                    }
                }
            ]
        },
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {"index": 0, "function": {"arguments": ' "access"}'}}
                        ]
                    }
                }
            ]
        },
        {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}},
    ]
    stream = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    thoughts: list[str] = []

    async def on_reasoning(text):
        thoughts.append(text)

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, text=stream, headers={"content-type": "text/event-stream"}
                )
            ),
        ) as client:
            return await service._complete(
                client, "m", [], [], must_answer=False, on_reasoning=on_reasoning
            )

    message, usage = asyncio.run(complete())

    assert thoughts == ["Look ", "it up."]
    assert message["tool_calls"] == [
        {
            "id": "c1",
            "type": "function",
            "function": {"name": "search_docs", "arguments": '{"query": "access"}'},
        }
    ]
    assert usage == {"prompt_tokens": 7, "completion_tokens": 2}


def test_complete__passes_on_the_answer_while_it_is_written():
    pieces = ['{"answer": "Two ', '\\"big\\" ', 'ones.", "links": []}']
    chunks = [
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "function": {
                                    "name": "answer" if not i else "",
                                    "arguments": piece,
                                },
                            }
                        ]
                    }
                }
            ]
        }
        for i, piece in enumerate(pieces)
    ]
    stream = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    written: list[str] = []

    async def on_answer(text):
        written.append(text)

    async def complete():
        async with httpx.AsyncClient(
            base_url="http://model",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, text=stream, headers={"content-type": "text/event-stream"}
                )
            ),
        ) as client:
            return await service._complete(
                client, "m", [], [], must_answer=True, on_answer=on_answer
            )

    asyncio.run(complete())

    assert written == ["Two ", 'Two "big" ', 'Two "big" ones.']


def test_ask_assistant_stream__sends_each_step_then_the_answer(client, model):
    replies, _ = model
    replies += [
        tool_call("search_docs", query="access"),
        tool_call("answer", answer="Request it in the Marketplace.", links=[]),
    ]
    assert consent(client).status_code == 200

    response = client.post(f"{ENDPOINT}/stream", json=QUESTION)

    events = [
        (
            block.split("\n")[0].removeprefix("event: "),
            json.loads(block.split("data: ", 1)[1]),
        )
        for block in response.text.strip().split("\n\n")
    ]
    assert [name for name, _ in events] == ["step"] * 4 + ["answer_delta", "answer"]
    assert events[2][1] == {
        "index": 1,
        "title": 'Searched the documentation for "access"',
        "detail": "",
    }
    assert events[3][1]["index"] == 1
    assert events[3][1]["detail"]
    assert events[4][1] == {"text": "Request it in the Marketplace."}
    assert events[5][1]["answer"] == "Request it in the Marketplace."


def test_ask_assistant_stream__sends_an_error_event(client, model):
    response = client.post(f"{ENDPOINT}/stream", json=QUESTION)

    assert "event: error" in response.text
    assert '"status":403' in response.text.replace(" ", "")


@pytest.fixture
def provider_headers(model, monkeypatch):
    replies, _ = model
    replies.append(tool_call("answer", answer="Hi.", links=[]))
    sent: dict = {}
    scripted = service._complete

    async def complete(client, *args, **kwargs):
        sent.update(client.headers)
        return await scripted(client, *args, **kwargs)

    monkeypatch.setattr(service, "_complete", complete)
    return sent


def test_ask_assistant__tells_a_local_model_who_asks(
    client, provider_headers, monkeypatch
):
    UserFactory(external_id="alice@example.com")
    monkeypatch.setattr(settings, "ASSISTANT_BASE_URL", "http://localhost:8765/v1")
    headers = {"X-User": "alice@example.com"}

    assert consent(client, headers, "model (localhost)").status_code == 200
    assert client.post(ENDPOINT, json=QUESTION, headers=headers).status_code == 200
    assert provider_headers["x-user"] == "alice@example.com"


def test_ask_assistant__never_tells_a_remote_model_who_asks(client, provider_headers):
    UserFactory(external_id="alice@example.com")

    assert ask(client, {"X-User": "alice@example.com"}).status_code == 200
    assert "x-user" not in provider_headers


def test_ask_assistant__never_tells_the_model_who_asks_with_oidc(
    client, provider_headers, monkeypatch
):
    UserFactory(external_id="alice@example.com")
    monkeypatch.setattr(settings, "OIDC_ENABLED", True)

    assert ask(client, {"X-User": "alice@example.com"}).status_code == 200
    assert "x-user" not in provider_headers


def test_ask_assistant__puts_the_session_on_the_trace(client, model, monkeypatch):
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    spans = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(spans))
    monkeypatch.setattr(service, "_TRACER", provider.get_tracer("test"))
    model[0].append(tool_call("answer", answer="Hi.", links=[]))
    assert consent(client).status_code == 200

    response = client.post(ENDPOINT, json={**QUESTION, "session_id": "run:case:1"})

    assert response.status_code == 200, response.text
    (span,) = spans.get_finished_spans()
    assert span.attributes["session.id"] == "run:case:1"
    assert span.attributes["assistant.question_id"] == response.json()["id"]


def test_ask_assistant__rejects_a_long_session_id(client, model):
    response = client.post(ENDPOINT, json={**QUESTION, "session_id": "x" * 101})

    assert response.status_code == 422


def test_linked__keeps_known_links_as_sources_and_unlinks_the_rest(monkeypatch):
    monkeypatch.setattr(settings, "DOCS_URL", "https://docs.example")
    seen = '"https://docs.example/access"'

    answer, links = service._linked(
        "Open the [Marketplace](/marketplace), read [Access](https://docs.example/access)"
        " or [this](https://evil.example).",
        seen,
    )

    assert answer == (
        "Open the [Marketplace](/marketplace), read [Access](https://docs.example/access)"
        " or this."
    )
    assert [link.url for link in links] == [
        "/marketplace",
        "https://docs.example/access",
    ]


def test_models__lists_the_tool_models_of_the_provider(monkeypatch):
    monkeypatch.setattr(settings, "ASSISTANT_MODELS", [])
    monkeypatch.setattr(settings, "ASSISTANT_MODEL", "cheap/model")
    monkeypatch.setattr(settings, "ASSISTANT_PROVIDER_MODELS", True)
    monkeypatch.setattr(
        httpx,
        "get",
        lambda *_, **__: httpx.Response(
            200,
            json={
                "data": [
                    {"id": "b/tools", "supported_parameters": ["tools"]},
                    {"id": "c/no-tools", "supported_parameters": ["temperature"]},
                    {"id": "a/unknown"},
                    {"id": "b/tools:batch", "supported_parameters": ["tools"]},
                ]
            },
            request=httpx.Request("GET", "http://model/models"),
        ),
    )
    service._listing.update(models=(), at=None)

    assert service._models() == ["cheap/model", "a/unknown", "b/tools"]
    service._listing.update(models=(), at=None)


def test_summary__describes_a_result_in_plain_words():
    result = json.dumps(
        json.dumps(
            {
                "user": {
                    "id": "b72fca38-17ff-4259-a075-5aaa5973343c",
                    "first_name": "john",
                    "last_name": "scientist",
                },
                "can_become_admin": True,
                "data_products": [
                    {"id": "1", "name": f"Product {n}"} for n in range(7)
                ],
                "sections": [
                    {"page": "Input Ports", "heading": "Access", "url": "https://docs"}
                ],
            }
        )
    )

    assert service._summary(result) == (
        "User: john scientist\n"
        "Can become admin: yes\n"
        "Data products: Product 0, Product 1, Product 2, Product 3, Product 4 and 2 more\n"
        "Sections: Input Ports > Access"
    )


def test_ask_assistant__returns_a_proposed_access_request_without_requesting(
    client, model
):
    replies, _ = model
    UserFactory(external_id="alice")
    output_port = OutputPortFactory(name="Sales performance")
    replies += [
        tool_call("propose_access_request", output_port_id=str(output_port.id)),
        tool_call("answer", answer="Fill in the form below.", links=[]),
    ]

    response = ask(client, {"X-User": "alice"})

    assert response.status_code == 200, response.text
    assert response.json()["actions"] == [
        {
            "kind": "request_access",
            "title": "Request access to Sales performance",
            "path": "/marketplace/cart",
            "prefill": {},
            "output_port_id": str(output_port.id),
            "data_product_id": str(output_port.data_product_id),
            "request_id": None,
        }
    ]
    assert response.json()["steps"][-1]["title"] == "Prepared an access request"


def test_ask_assistant__prefills_the_owners_the_user_named(client, model):
    replies, _ = model
    alice = UserFactory(external_id="alice")
    replies += [
        tool_call("propose_form", form="create_data_product", owners=["me"]),
        tool_call("answer", answer="Fill in the form below.", links=[]),
    ]

    response = ask(client, {"X-User": "alice"})

    assert response.status_code == 200, response.text
    assert response.json()["actions"][0]["prefill"] == {"owners": [str(alice.id)]}


def test_ask_assistant__tells_the_model_who_the_user_is_without_a_tool_call(
    client, model
):
    replies, conversation = model
    user = UserFactory(external_id="alice")
    ExplorationFactory(owner=user, name="Mine")
    ExplorationFactory(name="Not mine")
    replies += [tool_call("answer", answer="You own Mine.", links=[])]

    response = ask(client, {"X-User": "alice"})

    assert response.status_code == 200, response.text
    assert [step["title"] for step in response.json()["steps"]] == [
        'Searched the documentation for "What do I have here?"'
    ]
    assert "Mine" in conversation[0]["content"]
    assert "Not mine" not in conversation[0]["content"]


def test_usage_found__puts_each_result_under_its_own_step():
    async def run():
        usage = service._Usage(uuid4(), "m")
        await usage.noted("Checked your permissions")
        await usage.noted("Searched the Data Products")
        await usage.found(json.dumps({"actions": ["a", "b"]}))
        await usage.found(json.dumps({"data_products": [{"name": "Sales"}]}))
        first = await usage.step("Opened an Output Port", "")
        await usage.found(json.dumps({"name": "Revenue"}), first)
        return usage.trace

    trace = asyncio.run(run())

    assert [step.detail for step in trace] == [
        "",
        "Data products: Sales",
        "Name: Revenue",
    ]


def test_provider_models__retries_a_failed_listing_after_a_minute(monkeypatch):
    calls = []

    def get(*_, **__):
        calls.append(1)
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "get", get)
    service._listing.update(models=(), at=None)

    assert service._provider_models() == ()
    assert service._provider_models() == ()
    assert len(calls) == 1

    service._listing["at"] -= service.MODELS_RETRY_SECONDS + 1

    assert service._provider_models() == ()
    assert len(calls) == 2


def test_usage_think__keeps_streamed_thinking_in_one_step():
    async def run():
        sent = []

        async def on_step(index, step):
            sent.append(step.detail)

        usage = service._Usage(uuid4(), "m", on_step=on_step)
        for chunk in ["Let me check.\n", "x" * service.THOUGHT_CHUNK, "done"]:
            await usage.think(chunk)
        return usage.trace, sent

    trace, sent = asyncio.run(run())

    assert [step.title for step in trace] == [service.THINKING]
    assert trace[0].detail.endswith("done")
    assert len(sent) == 2


def test_ask_assistant__gives_the_model_the_docs_for_the_question(client, model):
    replies, sent = model
    replies.append(tool_call("answer", answer="Hi.", links=[]))
    assert consent(client).status_code == 200

    assert client.post(ENDPOINT, json=QUESTION).status_code == 200

    system = sent[0]["content"]
    assert "Documentation that matches the question: " in system
    assert service.settings.DOCS_URL in system.split("Documentation that matches")[1]
    assert f"This portal runs version {service.API_VERSION} " in system
    assert "The portal's own glossary for this version" in system
    assert "**Output Port**" in system


def test_update_assistant_settings__puts_the_organisation_context_in_the_prompt(
    client, model
):
    replies, sent = model
    replies.append(tool_call("answer", answer="Hi.", links=[]))
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[Action.GLOBAL__UPDATE_CONFIGURATION]
    )
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
    context = "We are Acme Pharma. Ask the data office on #data-help."

    saved = client.put(f"{ENDPOINT}/settings", json={"organisation_context": context})

    assert saved.status_code == 200, saved.text
    assert client.get(f"{ENDPOINT}/settings").json() == {
        "organisation_context": context
    }
    assert ask(client).status_code == 200
    assert context in sent[0]["content"]


def test_update_assistant_settings__only_for_admins(client):
    UserFactory(external_id=settings.DEFAULT_USERNAME)

    saved = client.put(f"{ENDPOINT}/settings", json={"organisation_context": "x"})

    assert saved.status_code == 403
    assert client.get(f"{ENDPOINT}/settings").json() == {"organisation_context": ""}


CHAT = {
    "messages": [
        {"role": "user", "content": "What is an Output Port?"},
        {
            "role": "assistant",
            "content": "A shared dataset.",
            "question_id": None,
            "links": [{"title": "Output Ports", "url": "https://docs.example/op"}],
        },
    ]
}


def test_save_assistant_chat__keeps_a_chat_for_its_owner_only(client):
    UserFactory(external_id="alice")
    UserFactory(external_id="bob")
    chat_id = str(uuid4())
    alice, bob = {"X-User": "alice"}, {"X-User": "bob"}

    assert (
        client.put(f"{ENDPOINT}/chats/{chat_id}", json=CHAT, headers=alice).status_code
        == 200
    )

    assert client.get(f"{ENDPOINT}/chats", headers=alice).json()["chats"] == [
        {"id": chat_id, "title": "What is an Output Port?", "updated_at": ANY}
    ]
    opened = client.get(f"{ENDPOINT}/chats/{chat_id}", headers=alice).json()
    assert opened["messages"][1]["links"] == CHAT["messages"][1]["links"]
    assert client.get(f"{ENDPOINT}/chats", headers=bob).json()["chats"] == []
    assert client.get(f"{ENDPOINT}/chats/{chat_id}", headers=bob).status_code == 404
    assert (
        client.put(f"{ENDPOINT}/chats/{chat_id}", json=CHAT, headers=bob).status_code
        == 404
    )


def test_get_assistant_chats__forgets_chats_a_month_after_their_last_question(
    client, session
):
    user = UserFactory(external_id="alice")
    alice = {"X-User": "alice"}
    old = AssistantChatFactory(
        user_id=user.id, updated_at=naive_utc_now() - timedelta(days=31)
    ).id
    recent = str(uuid4())
    client.put(f"{ENDPOINT}/chats/{recent}", json=CHAT, headers=alice)

    assert [
        chat["id"]
        for chat in client.get(f"{ENDPOINT}/chats", headers=alice).json()["chats"]
    ] == [recent]
    assert client.get(f"{ENDPOINT}/chats/{old}", headers=alice).status_code == 404


def test_rate_assistant_answer__keeps_the_reason_and_the_rated_chat(
    client, session, model
):
    UserFactory(external_id="alice")
    assert consent(client, {"X-User": "alice"}).status_code == 200
    replies, _ = model
    replies.append(tool_call("answer", answer="Yes.", links=[]))
    question_id = ask(client, {"X-User": "alice"}).json()["id"]
    client.put(
        f"{ENDPOINT}/chats/{uuid4()}",
        json={
            "messages": [
                {"role": "user", "content": "Who owns it?"},
                {"role": "assistant", "content": "Yes.", "question_id": question_id},
            ]
        },
        headers={"X-User": "alice"},
    )

    response = client.put(
        f"{ENDPOINT}/questions/{question_id}/rating",
        json={"helpful": False, "reason": "wrong", "comment": "It is not in Sales"},
        headers={"X-User": "alice"},
    )

    assert response.status_code == 200
    question = recorded(session)
    assert (question.helpful, question.reason, question.comment) == (
        False,
        "wrong",
        "It is not in Sales",
    )
    assert (question.question, question.answer) == ("Who owns it?", "Yes.")


def test_rate_assistant_answer__drops_the_text_when_the_answer_turns_helpful(
    client, session, model
):
    UserFactory(external_id="alice")
    assert consent(client, {"X-User": "alice"}).status_code == 200
    replies, _ = model
    replies.append(tool_call("answer", answer="Yes.", links=[]))
    question_id = ask(client, {"X-User": "alice"}).json()["id"]
    client.put(
        f"{ENDPOINT}/chats/{uuid4()}",
        json={
            "messages": [
                {"role": "user", "content": "Who owns it?"},
                {"role": "assistant", "content": "Yes.", "question_id": question_id},
            ]
        },
        headers={"X-User": "alice"},
    )

    for helpful in (False, True):
        client.put(
            f"{ENDPOINT}/questions/{question_id}/rating",
            json={"helpful": helpful},
            headers={"X-User": "alice"},
        )

    question = recorded(session)
    assert (question.helpful, question.question, question.answer) == (True, None, None)
