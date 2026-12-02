from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from sustaincheck.config import get_settings
from sustaincheck.logging_setup import setup_logging

app = typer.Typer(
    help="SustainCheck: build the report library and search it.", no_args_is_help=True
)


@app.callback()
def _main(
    log_level: Annotated[
        str | None, typer.Option("--log-level", help="Override logging.level from config.")
    ] = None,
) -> None:
    setup_logging(log_level or get_settings().logging.level)


@app.command()
def config() -> None:
    """Print the resolved settings (YAML + .env + environment)."""
    typer.echo(get_settings().model_dump_json(indent=2))


@app.command()
def ingest(
    pdfs: Annotated[
        list[Path] | None,
        typer.Argument(help="PDFs to ingest. Default: every report in paths.raw_dir."),
    ] = None,
    force: Annotated[
        bool, typer.Option("--force", help="Re-parse and re-embed even if cached.")
    ] = False,
) -> None:
    """Build the report library: parse -> chunk -> embed -> store."""
    from sustaincheck.factory import build_chunker, build_embedder, build_store
    from sustaincheck.pipelines.build_library import discover_reports, ingest_reports

    settings = get_settings()
    paths = [p.resolve() for p in pdfs] if pdfs else discover_reports(settings)
    results = ingest_reports(
        paths,
        settings,
        build_chunker(settings),
        build_embedder(settings),
        build_store(settings),
        force=force or None,
    )
    for r in results:
        status = "skipped (already embedded)" if r.skipped else "embedded"
        typer.echo(f"{r.source}: {r.num_chunks} chunks, {status}")


@app.command()
def search(
    query: Annotated[str, typer.Argument(help="Question or claim to look up.")],
    k: Annotated[int | None, typer.Option("-k", help="Number of results.")] = None,
    source: Annotated[str | None, typer.Option(help="Only search this report.")] = None,
    full: Annotated[bool, typer.Option("--full", help="Print whole chunks.")] = False,
) -> None:
    """Search the report library."""
    from sustaincheck.factory import build_retriever

    results = build_retriever(get_settings()).search(query, k=k, source=source)
    if not results:
        typer.echo("No results. Has the library been built? Run `sustaincheck ingest`.")
        raise typer.Exit(1)
    for rank, r in enumerate(results, 1):
        text = r.text if full else r.text[:300].replace("\n", " ") + "..."
        typer.echo(f"\n#{rank} [{r.score:.3f}] {r.id}\n{text}")


@app.command()
def serve(
    host: Annotated[str | None, typer.Option(help="Override api.host from config.")] = None,
    port: Annotated[int | None, typer.Option(help="Override api.port from config.")] = None,
) -> None:
    """Start the web API. Loads the model once, then answers requests (docs at /docs)."""
    import uvicorn

    from sustaincheck.api.app import create_app

    cfg = get_settings().api
    uvicorn.run(create_app(), host=host or cfg.host, port=port or cfg.port)


@app.command(name="eval")
def evaluate(
    source: Annotated[
        str | None, typer.Option(help="Report to check. Default: every report in the library.")
    ] = None,
) -> None:
    """Run retrieval checks: sanity, self-retrieval, relevance gap, known-answer questions."""
    from sustaincheck.evaluation import retrieval_checks as checks
    from sustaincheck.factory import build_retriever

    settings = get_settings()
    retriever = build_retriever(settings)
    questions = checks.load_known_answers(settings.paths.eval_questions)
    sources = [source] if source else retriever.store.list_sources()
    if not sources:
        typer.echo("Library is empty. Run `sustaincheck ingest` first.")
        raise typer.Exit(1)

    for src in sources:
        typer.echo(f"\n=== {src} ===")
        s = checks.sanity_check(retriever, src)
        typer.echo(
            f"Sanity: {s.num_vectors} vectors, dim {s.dimension}, normalised. "
            f"Chunk-to-chunk cosine mean {s.mean_pairwise_cosine:.3f}, "
            f"max {s.max_pairwise_cosine:.3f}"
        )
        for w in s.warnings:
            typer.echo(f"  WARNING: {w}")

        sr = checks.self_retrieval(retriever, src)
        typer.echo(
            f"Self-retrieval ({sr.sample_size} chunks): top-1 {sr.top1:.0%}, top-3 {sr.top3:.0%}"
        )

        g = checks.relevance_gap(retriever, src)
        typer.echo(
            f"Relevance gap: relevant {g.relevant_score:.3f}, "
            f"unrelated {g.unrelated_score:.3f}, gap {g.gap:.3f}"
        )
        if g.gap <= 0:
            typer.echo("  WARNING: unrelated query scored as high as a relevant one.")

        if items := questions.get(src):
            ka = checks.known_answers(retriever, src, items)
            hits = ", ".join(f"hit@{k} {v:.0%}" for k, v in ka.hit_at.items())
            typer.echo(f"Known answers ({ka.total} questions): {hits}, MRR {ka.mrr:.2f}")
            for qa in ka.misses:
                typer.echo(f"  missed: {qa.question} [{qa.answer}]")


if __name__ == "__main__":
    app()
