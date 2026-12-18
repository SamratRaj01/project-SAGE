from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

import typer

from sustaincheck.config import Settings, get_settings, without_facts, without_reranking
from sustaincheck.interfaces import LLMError
from sustaincheck.logging_setup import setup_logging
from sustaincheck.schemas import Answer, ClaimVerdict, Evidence, KnownAnswer

app = typer.Typer(
    help="SustainCheck: build the report library and search it.", no_args_is_help=True
)

NoRerank = Annotated[
    bool, typer.Option("--no-rerank", help="Search without the reranker for this run.")
]
NoFacts = Annotated[
    bool, typer.Option("--no-facts", help="Search without the fact entries for this run.")
]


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
    from sustaincheck.factory import (
        build_chunker,
        build_embedder,
        build_fact_store,
        build_store,
    )
    from sustaincheck.pipelines.build_library import (
        check_reports,
        discover_reports,
        ingest_reports,
    )

    settings = get_settings()
    paths = [p.resolve() for p in pdfs] if pdfs else discover_reports(settings)
    try:
        check_reports(paths, settings)
    except (FileNotFoundError, ValueError) as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from None
    results = ingest_reports(
        paths,
        settings,
        build_chunker(settings),
        build_embedder(settings),
        build_store(settings),
        build_fact_store(settings),
        force=force or None,
    )
    for r in results:
        status = "skipped (already embedded)" if r.skipped else "embedded"
        typer.echo(f"{r.source}: {r.num_chunks} chunks, {r.num_facts} facts, {status}")


def _search_settings(no_rerank: bool, no_facts: bool) -> Settings:
    settings = without_reranking(get_settings()) if no_rerank else get_settings()
    return without_facts(settings) if no_facts else settings


@app.command()
def search(
    query: Annotated[str, typer.Argument(help="Question or claim to look up.")],
    k: Annotated[int | None, typer.Option("-k", help="Number of results.")] = None,
    source: Annotated[str | None, typer.Option(help="Only search this report.")] = None,
    full: Annotated[bool, typer.Option("--full", help="Print whole chunks.")] = False,
    no_rerank: NoRerank = False,
    no_facts: NoFacts = False,
) -> None:
    """Search the report library."""
    from sustaincheck.factory import build_retriever

    settings = _search_settings(no_rerank, no_facts)
    results = build_retriever(settings).search(query, k=k, source=source)
    if not results:
        typer.echo("No results. Has the library been built? Run `sustaincheck ingest`.")
        raise typer.Exit(1)
    for rank, r in enumerate(results, 1):
        text = r.text if full else r.text[:300].replace("\n", " ") + "..."
        scores = f"{r.score:.3f}"
        if r.rerank_score is not None:
            scores += f" | rerank {r.rerank_score:.3f}"
        typer.echo(f"\n#{rank} [{scores}] {r.id}\n{text}")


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
    no_rerank: NoRerank = False,
    no_facts: NoFacts = False,
) -> None:
    """Run retrieval checks: sanity, self-retrieval, relevance gap, known-answer questions."""
    from sustaincheck.evaluation import retrieval_checks as checks
    from sustaincheck.factory import build_retriever

    settings = _search_settings(no_rerank, no_facts)
    rr = settings.reranking
    typer.echo(
        f"Reranking: on ({rr.model_name}, top {rr.candidates})" if rr.enabled else "Reranking: off"
    )
    facts_on = rr.enabled and settings.facts.enabled
    typer.echo(f"Facts: on (top {settings.facts.candidates})" if facts_on else "Facts: off")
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
            by_kind = checks.known_answers_by_kind(retriever, src, items)
            for kind, ka in by_kind.items():
                hits = ", ".join(f"hit@{k} {v:.0%}" for k, v in ka.hit_at.items())
                typer.echo(f"Known answers [{kind}] ({ka.total}): {hits}, MRR {ka.mrr:.2f}")
            for qa in by_kind["all"].misses:
                typer.echo(f"  missed ({qa.kind}): {qa.question} [{qa.answer}]")


@app.command(name="eval-compare")
def compare() -> None:
    """Compare vector-only, reranked and reranked + facts search, per kind of question."""
    from sustaincheck.evaluation import retrieval_checks as checks
    from sustaincheck.factory import build_retriever

    on = get_settings()
    setups = {
        "vector only": build_retriever(_search_settings(no_rerank=True, no_facts=True)),
        "+ reranker": build_retriever(_search_settings(no_rerank=False, no_facts=True)),
        "+ facts": build_retriever(on),
    }
    for src, items in checks.load_known_answers(on.paths.eval_questions).items():
        typer.echo(f"\n=== {src} ===\n{'':22}" + "".join(f"{name:>24}" for name in setups))
        typer.echo(f"{'hit@1 / hit@5 / MRR':22}")
        by_kind = [checks.known_answers_by_kind(r, src, items) for r in setups.values()]
        for kind, first in by_kind[0].items():
            cells = [
                f"{b[kind].hit_at[1]:.0%} / {b[kind].hit_at[5]:.0%} / {b[kind].mrr:.2f}"
                for b in by_kind
            ]
            typer.echo(f"{f'{kind} ({first.total})':22}" + "".join(f"{c:>24}" for c in cells))
        for words in (6, 30):
            snippets = [
                checks.self_retrieval(r, src, sample_size=100, words=words) for r in setups.values()
            ]
            typer.echo(
                f"{f'{words}-word snippets':22}"
                + "".join(f"{f'{s.top1:.0%} / {s.top3:.0%} (top 3)':>24}" for s in snippets)
            )
        speeds = [checks.search_speed(r, [i.question for i in items]) for r in setups.values()]
        typer.echo(
            f"{'ms, median / p95':22}"
            + "".join(f"{f'{s.median * 1000:.0f} / {s.p95 * 1000:.0f}':>24}" for s in speeds)
        )
        typer.echo("Missed with everything on:")
        for qa in by_kind[-1]["all"].misses:
            typer.echo(f"  ({qa.kind}) {qa.question} [{qa.answer!r}]")


ExtractOnly = Annotated[
    bool, typer.Option("--extract-only", help="List the claims without checking them.")
]
VERDICT_LABELS = {
    "holds_up": "HOLDS UP",
    "needs_a_fix": "NEEDS A FIX",
    "no_source_found": "NO SOURCE FOUND",
}


@app.command()
def check(
    draft: Annotated[Path, typer.Argument(help="Text file with the draft, or - for stdin.")],
    extract_only: ExtractOnly = False,
    as_json: Annotated[bool, typer.Option("--json", help="Print the full result.")] = False,
) -> None:
    """Check each claim in a draft against the report library."""
    from sustaincheck.factory import build_extractor, build_llm, build_verifier
    from sustaincheck.pipelines.check_draft import check_draft

    settings = get_settings()
    try:
        raw = sys.stdin.buffer.read() if str(draft) == "-" else draft.read_bytes()
        text = raw.decode("utf-8")
        llm = build_llm(settings)
        verifier = None if extract_only else build_verifier(settings, llm)
        extractor = build_extractor(settings, llm)
        result = check_draft(text, extractor, settings.checking.max_words, verifier)
    except UnicodeDecodeError:
        typer.echo("Error: the draft must be a plain-text (UTF-8) file.", err=True)
        raise typer.Exit(1) from None
    except (OSError, ValueError, LLMError) as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from None

    if as_json:
        typer.echo(result.model_dump_json(indent=2))
        return
    typer.echo(f"{len(result.claims)} claims")
    for c in result.claims:
        typer.echo(f'\n{c.id} [{c.type}] "{c.quote}"')
        if c.result:
            _print_verdict(c.result)
        else:
            typer.echo(f"   {c.text}")
    if result.not_checked:
        typer.echo(f"\nNot checked: {', '.join(n.text for n in result.not_checked)}")


def _print_verdict(v: ClaimVerdict) -> None:
    reason = f" ({v.reason.replace('_', ' ')})" if v.reason else ""
    typer.echo(f"   {VERDICT_LABELS[v.verdict]}{reason}  {v.explanation}".rstrip())
    for e in v.evidence:
        _print_evidence(e, "   ")
    if v.rewrite:
        typer.echo(f"   suggested: {v.rewrite}")


def _print_evidence(e: Evidence, indent: str) -> None:
    pages = f", p. {', '.join(map(str, e.pages))}" if e.pages else ""
    typer.echo(f"{indent}source: {e.report_title}, {e.report_date}{pages}")
    typer.echo(f'{indent}quote: "{" ".join(e.quote.split())}"')


@app.command()
def ask(
    question: Annotated[str, typer.Argument(help="Question about the reports.")],
    as_json: Annotated[bool, typer.Option("--json", help="Print the full result.")] = False,
) -> None:
    """Answer a question from the report library, citing the report's exact words."""
    from sustaincheck.factory import build_answerer

    try:
        answer = build_answerer(get_settings()).answer(question)
    except (ValueError, LLMError) as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from None

    if as_json:
        typer.echo(answer.model_dump_json(indent=2))
        return
    typer.echo(answer.text)
    for e in answer.evidence:
        _print_evidence(e, "")


@app.command(name="eval-answers")
def evaluate_answers(
    kinds: Annotated[
        list[str] | None,
        typer.Option("--kind", help="Kind of question to ask (repeatable). Default: all."),
    ] = None,
    source: Annotated[str | None, typer.Option(help="Report to ask about. Default: all.")] = None,
) -> None:
    """Ask the known-answer and unanswerable questions and score the answers (paid)."""
    from sustaincheck.evaluation import answer_checks as checks
    from sustaincheck.evaluation.retrieval_checks import load_known_answers
    from sustaincheck.factory import build_answerer

    settings = get_settings()
    known = load_known_answers(settings.paths.eval_questions)
    unanswerable = checks.load_unanswerable(settings.paths.eval_unanswerable)
    sources = [source] if source else sorted(known.keys() | unanswerable.keys())
    try:
        answerer = build_answerer(settings)
        scores: list[checks.AnswerScore] = []
        by_kind: dict[str, list[tuple[KnownAnswer, Answer]]] = {}
        for qa in (qa for src in sources for qa in known.get(src, [])):
            if not kinds or qa.kind in kinds:
                by_kind.setdefault(qa.kind, []).append((qa, answerer.answer(qa.question)))
        scores += [checks.score_known(kind, cases) for kind, cases in by_kind.items()]
        if not kinds or "unanswerable" in kinds:
            questions = [q for src in sources for q in unanswerable.get(src, [])]
            scores.append(checks.score_unanswerable([(q, answerer.answer(q)) for q in questions]))
    except (ValueError, LLMError) as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from None

    for s in scores:
        if s.kind == "unanswerable":
            typer.echo(f"{s.kind}: declined {s.total - s.answered}/{s.total}")
        else:
            typer.echo(f"{s.kind}: answered {s.answered}/{s.total}, cited {s.cited}/{s.total}")
    for s in scores:
        for question, answer in s.misses:
            typer.echo(f"\n[{s.kind}] {question}\n   {answer.text}")
            for e in answer.evidence:
                _print_evidence(e, "   ")


@app.command(name="eval-claims")
def evaluate_claims(extract_only: ExtractOnly = False) -> None:
    """Compare the claims and verdicts on the test drafts with the expected ones."""
    from sustaincheck.evaluation import claim_checks as checks
    from sustaincheck.factory import build_extractor, build_llm, build_verifier
    from sustaincheck.pipelines.check_draft import check_draft

    settings = get_settings()
    try:
        llm = build_llm(settings)
        extractor = build_extractor(settings, llm)
        verifier = None if extract_only else build_verifier(settings, llm)
        results = [
            (case, check_draft(case.draft, extractor, settings.checking.max_words, verifier).claims)
            for case in checks.load_test_drafts(settings.paths.test_drafts)
        ]
    except (ValueError, LLMError) as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1) from None

    expected = found = extra = wrong_type = 0
    for case, claims in results:
        s = checks.score_extraction(case, claims)
        expected, found = expected + len(case.claims), found + s.found
        extra, wrong_type = extra + len(s.extra), wrong_type + s.wrong_type
        typer.echo(f"{case.id}: {s.found}/{len(case.claims)} found, {len(s.extra)} extra")
        for m in s.missed:
            typer.echo(f'  missed [{m.type}]: "{m.quote}"')
        for c in claims if verifier else []:
            typer.echo(f'  "{c.quote}"')
            _print_verdict(c.result)
        if verifier and case.claims:
            typer.echo(f"  expected: {', '.join(e.verdict for e in case.claims)}")
    typer.echo(
        f"\n{llm.model}: {found}/{expected} claims found, {expected - found} missed, "
        f"{extra} wrongly included, {wrong_type} with the wrong type"
    )
    if verifier:
        v = [checks.score_verdicts(case, claims) for case, claims in results]
        typer.echo(
            f"Caught {sum(s.caught for s in v)}/{sum(s.wrong for s in v)} wrong claims, "
            f"{sum(s.false_alarms for s in v)}/{sum(s.correct for s in v)} false alarms, "
            f"same verdict on {sum(s.same_verdict for s in v)}/{expected}"
        )


if __name__ == "__main__":
    app()
