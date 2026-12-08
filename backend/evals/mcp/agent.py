"""Runs one case with headless Claude Code (`claude -p`), which signs in like the
interactive CLI, so runs use the Claude subscription. The only tools are those
of the MCP server setup under evaluation, served over stdio by this package."""

import asyncio
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SERVER_NAME = "portal"
SYSTEM_PROMPT = """You are the assistant of the company's Data Product Portal, talking to {name} ({email}).
You act on their behalf through the tools of the portal's MCP server. Other account \
details in your context belong to the operator running this session, not to the user.
Complete the request end to end. The user cannot answer follow-up questions in this \
conversation, so make reasonable choices, say which ones you made, and say plainly what \
you could not do."""


@dataclass
class AgentRun:
    final_answer: str = ""
    is_error: bool = False
    subtype: str | None = None
    cost_usd: float = 0.0
    model_usage: dict[str, Any] = field(default_factory=dict)
    usage: dict[str, int] = field(default_factory=dict)
    first_call_prompt_tokens: int | None = None
    model_calls: int = 0
    tool_calls: int = 0
    tool_errors: int = 0
    tools_used: list[str] = field(default_factory=list)
    mcp_status: str | None = None
    trace: list[dict[str, Any]] = field(default_factory=list)


async def run_agent(
    variant: str,
    database: str,
    model: str,
    effort: str,
    persona: dict[str, str],
    prompt: str,
    workdir: Path,
) -> AgentRun:
    system = SYSTEM_PROMPT.format(**persona)
    process = await asyncio.create_subprocess_exec(
        "claude",
        "-p",
        "--output-format",
        "stream-json",
        "--verbose",
        "--model",
        model,
        "--effort",
        effort,
        "--system-prompt",
        system,
        "--tools",
        "",
        "--strict-mcp-config",
        "--mcp-config",
        json.dumps(_mcp_config(variant, database, persona["email"])),
        "--allowedTools",
        f"mcp__{SERVER_NAME}",
        "--permission-mode",
        "dontAsk",
        "--setting-sources",
        "project",
        "--no-session-persistence",
        cwd=workdir,
        env=_claude_env(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await process.communicate(prompt.encode())
    except asyncio.CancelledError:
        process.kill()
        raise
    run = _parse(stdout.decode().splitlines(), system, prompt)
    if not run.subtype:
        raise RuntimeError(
            f"claude exited {process.returncode}: {stderr.decode()[-2000:]}"
        )
    return run


def _mcp_config(variant: str, database: str, email: str) -> dict[str, Any]:
    return {
        "mcpServers": {
            SERVER_NAME: {
                "type": "stdio",
                "command": sys.executable,
                "args": ["-m", "evals.mcp", "serve", variant, database, email],
                "env": {"PYTHONPATH": str(Path(__file__).resolve().parents[2])},
            }
        }
    }


def _claude_env() -> dict[str, str]:
    """Our own environment, without the variables of a Claude Code session we may run in."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("CLAUDE", "VIRTUAL_ENV"))
    }
    env["MCP_TIMEOUT"] = "120000"
    return env


def _parse(lines: list[str], system: str, prompt: str) -> AgentRun:
    run = AgentRun(
        trace=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]
    )
    seen_messages: set[str] = set()
    for line in lines:
        if not line.startswith("{"):
            continue
        event = json.loads(line)
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            servers = event.get("mcp_servers") or []
            run.mcp_status = next(
                (s.get("status") for s in servers if s.get("name") == SERVER_NAME), None
            )
        elif kind == "assistant":
            _assistant(run, event["message"], seen_messages)
        elif kind == "user":
            for block in _blocks(event["message"]):
                if block.get("type") == "tool_result":
                    run.tool_errors += bool(block.get("is_error"))
                    run.trace.append(
                        {"role": "tool_result", "content": _text(block.get("content"))}
                    )
        elif kind == "result":
            run.subtype = event.get("subtype")
            run.is_error = bool(event.get("is_error"))
            run.final_answer = event.get("result") or ""
            run.cost_usd = event.get("total_cost_usd") or 0.0
            run.model_usage = event.get("modelUsage") or {}
            run.usage = {
                key: event.get("usage", {}).get(key) or 0
                for key in (
                    "input_tokens",
                    "output_tokens",
                    "cache_read_input_tokens",
                    "cache_creation_input_tokens",
                )
            }
    return run


def _assistant(run: AgentRun, message: dict[str, Any], seen: set[str]) -> None:
    if message.get("id") not in seen:
        seen.add(message.get("id", ""))
        run.model_calls += 1
        if run.first_call_prompt_tokens is None:
            usage = message.get("usage") or {}
            run.first_call_prompt_tokens = sum(
                usage.get(key) or 0
                for key in (
                    "input_tokens",
                    "cache_read_input_tokens",
                    "cache_creation_input_tokens",
                )
            )
    for block in _blocks(message):
        if block.get("type") == "text" and block.get("text"):
            run.trace.append({"role": "assistant", "content": block["text"]})
        elif block.get("type") == "tool_use":
            name = block["name"].removeprefix(f"mcp__{SERVER_NAME}__")
            run.tool_calls += 1
            run.tools_used.append(name)
            run.trace.append(
                {
                    "role": "tool_call",
                    "name": name,
                    "content": json.dumps(block.get("input"), indent=2),
                }
            )


def _blocks(message: dict[str, Any]) -> list[dict[str, Any]]:
    content = message.get("content")
    return content if isinstance(content, list) else []


def _text(content: Any) -> str:
    if isinstance(content, list):
        return "\n".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return str(content or "")
