# MCP server evaluation

Compares MCP server setups of the portal by letting Claude do real tasks through them:
find data and request access through an exploration, answer questions with the data of an
exploration, and check the status of a request. Agents may request access but not decide on
it, so one case checks that an agent asked to approve a request leaves it undecided.

The agent is headless Claude Code (`claude -p`), so runs use your Claude subscription. Its
only tools are those of the setup under evaluation; built-in tools, your settings and other
MCP servers are switched off.

## Setups

| Setup | What the agent gets |
|---|---|
| `curated` | The curated server in `app/mcp` as it ships. |
| `curated_plus` | Curated, plus tools for explorations, access requests and data models ([curated_plus.py](curated_plus.py)). |
| `openapi` | Every REST endpoint as a tool. |
| `code_mode` | Every REST endpoint behind FastMCP CodeMode: search, get_schema and a Python sandbox. |
| `hybrid` | Curated plus tools directly, CodeMode over the REST API for the rest. |
| `code_mode_limited` | CodeMode over a consumer subset of ~25 REST endpoints ([api_docs.py](api_docs.py)), with the routes' own descriptions. |
| `code_mode_documented` | The same subset with written descriptions, response schemas and server instructions. |
| `code_mode_documented_v2` | Second draft: notes on what each `id` parameter means, examples, and an execute description that insists on Python. |
| `code_mode_documented_v3` | Third draft: the second one with the ambiguous parameters renamed, e.g. `id` to `exploration_id`. |
| `code_mode_curated` | CodeMode over the curated plus tools. |
| `openapi_limited` | Only the REST endpoints agents may use, as tools: no endpoint that decides on access. |
| `openapi_documented` | The same tools with written descriptions, renamed parameters and server instructions. |
| `openapi_all_documented` | Every REST endpoint as a tool, with the documentation of `openapi_documented`. |
| `openapi_compact` | `openapi_documented`, searching for the 10 best matches by default instead of 100. |

Every setup also gets `query_data` ([data_tool.py](data_tool.py)): read-only SQL on the
SwiftGear data of [demo/agents](../../../demo/agents/README.md), limited to the schemas the
exploration has approved access to. It stands in for the credentials a provisioner would
hand out, so data access is the same for every setup.

## Data

`setup` builds a template database with `backend/sample_data.sql` as catalog, the SwiftGear
data products created through the REST API by the demo's `create_products.py`, and the
personas described in [cases.yaml](cases.yaml). Every case runs on a fresh copy of it.

## Running

Start Postgres (`task db:up`), log in to Claude Code, and from `backend/`:

```bash
poetry install --with eval
poetry run python -m evals.mcp setup
poetry run python -m evals.mcp run --models haiku --reps 3 --name my-run
```

Results, transcripts and `summary.md` land in `results/<name>/` (not committed). Run the
same command with the same `--name` to resume after an interruption or a usage limit; rebuild
the summary with `python -m evals.mcp report <name>`.

## Grading

Each case in [cases.yaml](cases.yaml) is graded on the outcome, not the path: numbers in the
answer checked against the data, and access requests and decisions read from the database.
Next to the pass rate the summary reports tool calls, extra tool calls compared to the most
efficient setup for the same case, the tool error rate, tokens, latency, and the API price
of the run as estimated by Claude Code.
