# Assistant: API key and model

The assistant (the witch or wizard in the sidebar) sends questions to an AI model. Without a key and a model it stays visible and tells users that it is not set up. What it does, and what it sends, is described in [Asking the assistant](../../../docs/docs/user-guide/assistant.md).

## 1. Get a key

[OpenRouter](https://openrouter.ai) is the default provider: one key gives access to models of many vendors.

1. Create an account and add credit.
2. Create a key on https://openrouter.ai/keys and give it a credit limit. The portal limits questions per user, not what you spend in total.

Use a separate key for each environment, so you can revoke one without breaking the others.

## 2. Choose a model

The model has to support `tools` and `tool_choice`. On https://openrouter.ai/models you can filter on both under supported parameters. Copy the name exactly, including the vendor: `openai/gpt-5.4-mini`.

`openai/gpt-5.4-mini` is the model we have evaluated, see [evals/assistant/results](../../evals/assistant/results). Evaluate another model before you switch to it, see [below](#4-evaluate-a-model).

To use a provider directly, also set `ASSISTANT_BASE_URL` and spell the model the way that provider does. It needs an OpenAI-compatible chat completions API. For OpenAI:

```dotenv
ASSISTANT_BASE_URL=https://api.openai.com/v1
ASSISTANT_MODEL=gpt-5.4-mini
```

After you change the model or the provider, every user has to agree to the privacy notice again.

## 3. Set them

```dotenv
ASSISTANT_API_KEY=<your key>
ASSISTANT_MODEL=openai/gpt-5.4-mini
```

| How you run the portal           | Where to put them                                                                                                                       | Then                       |
|----------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|----------------------------|
| `docker compose up`              | `.env` in the root of the repository                                                                                                    | Run `docker compose up -d` |
| Backend directly, from `backend` | `backend/.env`                                                                                                                          | Restart the backend        |
| Helm                             | `assistant.api_key` and `assistant.model`, see [Installation](../../../docs/docs/developer-guide/installation.md#assistant) | Upgrade the release        |

Both `.env` files are ignored by git. Never put the key in `.env.docker` or `example.env`: those are committed.

All other settings, such as the number of questions per hour, are listed in [Installation](../../../docs/docs/developer-guide/installation.md#assistant).

## 4. Evaluate a model

`evals/assistant/score.py` replays the conversations in `evals/assistant/journeys.json` (cases from the persona journeys, versioned) or `questions.json` (single questions). Code checks grade each answer first: phrases it must or must not contain, the links, the tools it called and whether it declined. A model judges only the facts a turn lists, pass or fail per fact. It calls the AI provider, so it costs money. Run it against a portal with the sample data and OIDC off:

1. Start the portal with the models you want to test and `ASSISTANT_QUESTIONS_PER_HOUR=1000`.
2. Pick the judge with `JUDGE_BASE_URL`, `JUDGE_API_KEY` and `JUDGE_MODEL`, any OpenAI-compatible endpoint. Without them it uses `sonnet` on the local Claude stand-in at `http://localhost:8765/v1`. For OpenRouter, a cheap and sensible start for both the answers and the judge is `openai/gpt-oss-120b`:

   ```bash
   export JUDGE_BASE_URL=https://openrouter.ai/api/v1 JUDGE_MODEL=openai/gpt-oss-120b
   export JUDGE_API_KEY=<your OpenRouter key>
   ```
3. Run it from `backend`:

   ```bash
   poetry run python -m evals.assistant.score --models haiku,sonnet --reps 3 --run <name>
   ```

   `--models` takes any model id the portal offers, such as `openai/gpt-oss-120b` on OpenRouter. `--only id,id` runs some cases, `--cases evals/assistant/questions.json` the single questions, `--no-judge` skips the judge and `--no-phoenix` the upload.

Each case runs `--reps` times. The summary shows per case how many runs passed, pass^k (all passed) and pass@k (at least one passed), and per model the mean pass rate with its spread over the runs. The full results go to `evals/assistant/results/<date>-<run>-<model>.json`. Every run of a case is one session in Phoenix, and the run is uploaded to Phoenix as a dataset with one experiment per model.

Check the judge against the answers people labelled in `evals/assistant/labels.json` with `poetry run python -m evals.assistant.score --calibrate`.

## When it doesn't work

| What you see                               | Likely cause                                                                                                                            |
|--------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| The assistant is not set up on this portal | The key or the model is empty in the running backend. Recreate the container or restart the backend after changing `.env`.              |
| The assistant could not reach its model    | Wrong key, no credit, a misspelled model, or a model without tool support. The backend log line `Model provider failed` has the reason. |
| The assistant took too long                | The model is too slow. Choose a faster one, or raise `ASSISTANT_TIMEOUT_SECONDS`.                                                       |

## Move back to an official release

This branch adds two database migrations, `c5d7e1f3a924` and `d8e2f4a6b1c3`, after the last migration of 0.8.1 (`c41e7a9d2b58`). Official releases don't know them, so a database that ran this branch fails to upgrade to them ("Can't locate revision d8e2f4a6b1c3"). Before you deploy an official release on that database:

1. Back up the database.
2. Remove the assistant's tables, with the chats, usage history and consents in them, and point the migration history back at 0.8.1:

   ```sql
   BEGIN;
   DROP TABLE assistant_chats;
   DROP TABLE assistant_questions;
   DROP TABLE assistant_consents;
   UPDATE alembic_version SET version_num = 'c41e7a9d2b58' WHERE version_num = 'd8e2f4a6b1c3';
   COMMIT;
   ```

   Plain `alembic downgrade` doesn't work here: the portal runs its migrations together with the plugins' own, which the alembic command line doesn't load.
3. Deploy the official release. Its migrations start from 0.8.1's last migration.
