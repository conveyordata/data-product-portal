import logging
from datetime import datetime
from pathlib import Path
from typing import Annotated, Optional

import typer

from evals.mcp.environment import RESULTS_DIR, configure

app = typer.Typer(
    help="Evaluate MCP server setups against agent scenarios.", no_args_is_help=True
)


@app.callback()
def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")


@app.command()
def setup() -> None:
    """Build the template portal database and the SwiftGear data database."""
    from evals.mcp.setup_env import build

    build()


@app.command()
def run(
    variants: Annotated[str, typer.Option(help="Comma separated MCP setups.")] = (
        "curated,curated_plus,openapi,code_mode,hybrid"
    ),
    models: Annotated[str, typer.Option(help="Comma separated: haiku, sonnet.")] = (
        "haiku,sonnet"
    ),
    cases: Annotated[str, typer.Option(help="Comma separated case ids or 'all'.")] = (
        "all"
    ),
    reps: int = 3,
    workers: int = 6,
    effort: str = "medium",
    timeout_s: int = 600,
    name: Annotated[
        Optional[str], typer.Option(help="Run directory name; reuse it to resume.")
    ] = None,
) -> None:
    """Run the cases and write results, traces and a summary to results/<name>."""
    from evals.mcp.report import write_markdown
    from evals.mcp.runner import load_cases
    from evals.mcp.runner import run as run_jobs
    from evals.mcp.variants import VARIANTS

    variant_list = variants.split(",")
    unknown = set(variant_list) - set(VARIANTS)
    if unknown:
        raise typer.BadParameter(
            f"Unknown setups {unknown}, choose from {list(VARIANTS)}"
        )
    case_ids = [case["id"] for case in load_cases()["cases"]]
    if cases != "all":
        case_ids = [case_id for case_id in case_ids if case_id in cases.split(",")]
    run_dir = RESULTS_DIR / (name or datetime.now().strftime("%Y%m%d-%H%M%S"))
    run_jobs(
        run_dir,
        variant_list,
        models.split(","),
        case_ids,
        reps,
        workers,
        effort,
        timeout_s,
    )
    typer.echo(write_markdown(run_dir).read_text())


@app.command(hidden=True)
def worker(run_dir: Path, index: int, workers: int) -> None:
    from evals.mcp.runner import worker as run_worker

    run_worker(run_dir, index, workers)


@app.command(hidden=True)
def serve(variant: str, database: str, user: str) -> None:
    """Serve one MCP setup over stdio, acting as user on a worker database."""
    configure(database, user)
    from evals.mcp.variants import build_server

    build_server(variant).run(transport="stdio", show_banner=False)


@app.command()
def report(name: str) -> None:
    """Rebuild the summary of a run."""
    from evals.mcp.report import write_markdown

    typer.echo(write_markdown(RESULTS_DIR / name).read_text())


if __name__ == "__main__":
    app()
