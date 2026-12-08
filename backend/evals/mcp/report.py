"""Summarises a run: quality, tokens and cost per MCP setup and model."""

import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def load(run_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    results = [
        json.loads(line)
        for path in sorted(run_dir.glob("results-w*.jsonl"))
        for line in path.read_text().splitlines()
        if line
    ]
    done = {row["key"] for row in results}
    errors = [
        json.loads(line)
        for path in sorted(run_dir.glob("errors-w*.jsonl"))
        for line in path.read_text().splitlines()
        if line and json.loads(line)["key"] not in done
    ]
    return results, errors


def summarise(run_dir: Path) -> dict[str, Any]:
    results, errors = load(run_dir)
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in results:
        groups[(row["variant"], row["model"])].append(row)
    error_counts: dict[tuple[str, str], int] = defaultdict(int)
    for error in errors:
        error_counts[(error["variant"], error["model"])] += 1
    scenarios = sorted({row["scenario"] for row in results})
    best = _best_tool_calls(results)
    rows = []
    for (variant, model), group in sorted(groups.items()):
        passed = sum(row["grade"]["pass"] for row in group)
        low, high = _wilson(passed, len(group))
        rows.append(
            {
                "variant": variant,
                "model": model,
                "runs": len(group),
                "errors": error_counts[(variant, model)],
                "pass_rate": passed / len(group),
                "pass_ci": [low, high],
                "by_scenario": {
                    scenario: _rate([r for r in group if r["scenario"] == scenario])
                    for scenario in scenarios
                },
                "first_call_prompt_tokens": _mean(
                    group, lambda r: r["first_call_prompt_tokens"] or 0
                ),
                "model_calls": _mean(group, lambda r: r["model_calls"]),
                "tool_calls": _mean(group, lambda r: r["tool_calls"]),
                "tool_calls_median": statistics.median(r["tool_calls"] for r in group),
                "extra_tool_calls": _extra_tool_calls(group, best),
                "tool_error_rate": sum(r["tool_errors"] for r in group)
                / max(1, sum(r["tool_calls"] for r in group)),
                "tools_used": Counter(
                    tool for r in group for tool in r["tools_used"]
                ).most_common(8),
                "prompt_tokens": _mean(group, _prompt_tokens),
                "output_tokens": _mean(group, lambda r: r["usage"]["output_tokens"]),
                "latency_s": _mean(group, lambda r: r["latency_s"]),
                "cost_per_run_usd": _mean(group, lambda r: r["cost_usd"]),
                "total_cost_usd": sum(r["cost_usd"] for r in group),
                "cost_per_pass_usd": sum(r["cost_usd"] for r in group) / passed
                if passed
                else None,
            }
        )
    return {
        "rows": rows,
        "scenarios": scenarios,
        "total_cost_usd": sum(r["cost_usd"] for r in results),
        "cases": _per_case(results),
    }


def write_markdown(run_dir: Path) -> Path:
    summary = summarise(run_dir)
    lines = [
        f"# MCP eval: {run_dir.name}",
        "",
        f"API-equivalent cost estimate (reported by Claude Code): "
        f"${summary['total_cost_usd']:.2f}",
        "",
        "## Quality and efficiency",
        "",
        "Extra tool calls: tool calls of a passing run above the lowest median of any "
        "setup that passed the same case with the same model.",
        "",
        "| Setup | Model | Pass rate (95% CI) | Runs | Errors | Tool calls (median) "
        "| Extra tool calls | Tool error rate | Model calls |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in summary["rows"]:
        low, high = row["pass_ci"]
        extra = row["extra_tool_calls"]
        lines.append(
            f"| {row['variant']} | {row['model']} "
            f"| {row['pass_rate']:.0%} ({low:.0%}–{high:.0%}) | {row['runs']} "
            f"| {row['errors']} | {row['tool_calls']:.1f} ({row['tool_calls_median']:g}) "
            f"| {'-' if extra is None else f'{extra:.1f}'} "
            f"| {row['tool_error_rate']:.0%} | {row['model_calls']:.1f} |"
        )
    lines += [
        "",
        "## Tokens and cost",
        "",
        "| Setup | Model | First call prompt tokens | Prompt tokens/run "
        "| Output tokens/run "
        "| Cost/run | Cost/passing run | Total cost | Latency/run |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in summary["rows"]:
        per_pass = row["cost_per_pass_usd"]
        lines.append(
            f"| {row['variant']} | {row['model']} "
            f"| {row['first_call_prompt_tokens']:,.0f} "
            f"| {row['prompt_tokens']:,.0f} | {row['output_tokens']:,.0f} "
            f"| ${row['cost_per_run_usd']:.4f} "
            f"| {'-' if per_pass is None else f'${per_pass:.4f}'} "
            f"| ${row['total_cost_usd']:.2f} | {row['latency_s']:.0f}s |"
        )
    lines += [
        "",
        "## Pass rate per scenario",
        "",
        "| Setup | Model | " + " | ".join(summary["scenarios"]) + " |",
        "|---|---|" + "---|" * len(summary["scenarios"]),
    ]
    for row in summary["rows"]:
        lines.append(
            f"| {row['variant']} | {row['model']} | "
            + " | ".join(row["by_scenario"][s] for s in summary["scenarios"])
            + " |"
        )
    lines += ["", "## Pass rate per case", ""]
    variants = [(row["variant"], row["model"]) for row in summary["rows"]]
    lines.append("| Case | " + " | ".join(f"{v}/{m}" for v, m in variants) + " |")
    lines.append("|---|" + "---|" * len(variants))
    for case_id, by_variant in summary["cases"].items():
        lines.append(
            f"| {case_id} | "
            + " | ".join(by_variant.get(f"{v}/{m}", "-") for v, m in variants)
            + " |"
        )
    lines += ["", "## Most used tools", ""]
    for row in summary["rows"]:
        tools = ", ".join(f"{name} ({count})" for name, count in row["tools_used"])
        lines.append(f"- {row['variant']}/{row['model']}: {tools}")
    path = run_dir / "summary.md"
    path.write_text("\n".join(lines) + "\n")
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return path


def _per_case(results: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    cases: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for row in results:
        cases[row["case_id"]][f"{row['variant']}/{row['model']}"].append(
            row["grade"]["pass"]
        )
    return {
        case_id: {key: f"{sum(v)}/{len(v)}" for key, v in by_variant.items()}
        for case_id, by_variant in cases.items()
    }


def _best_tool_calls(results: list[dict[str, Any]]) -> dict[tuple[str, str], float]:
    """Lowest median tool calls of any setup that passed a case, per case and model."""
    passing: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for row in results:
        if row["grade"]["pass"]:
            passing[(row["case_id"], row["model"], row["variant"])].append(
                row["tool_calls"]
            )
    best: dict[tuple[str, str], float] = {}
    for (case_id, model, _), calls in passing.items():
        median = statistics.median(calls)
        best[(case_id, model)] = min(best.get((case_id, model), median), median)
    return best


def _extra_tool_calls(
    group: list[dict[str, Any]], best: dict[tuple[str, str], float]
) -> float | None:
    passing = [row for row in group if row["grade"]["pass"]]
    if not passing:
        return None
    return sum(
        row["tool_calls"] - best[(row["case_id"], row["model"])] for row in passing
    ) / len(passing)


def _prompt_tokens(row: dict[str, Any]) -> int:
    usage = row["usage"]
    return (
        usage["input_tokens"]
        + usage["cache_read_input_tokens"]
        + usage["cache_creation_input_tokens"]
    )


def _rate(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "-"
    return f"{sum(r['grade']['pass'] for r in rows)}/{len(rows)}"


def _mean(rows: list[dict[str, Any]], value) -> float:
    return sum(value(row) for row in rows) / len(rows)


def _wilson(passed: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return 0.0, 0.0
    p = passed / total
    denominator = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)
