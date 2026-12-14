import ast
from pathlib import Path

import pytest

from sustaincheck import interfaces
from sustaincheck.embeddings.embedder import SentenceTransformerEmbedder
from sustaincheck.ingestion.chunker import DocumentChunker
from sustaincheck.llm.gemini import GeminiLLM
from sustaincheck.reranking.cross_encoder import CrossEncoderReranker
from sustaincheck.store.chroma_store import ChromaVectorStore

SRC = Path(__file__).resolve().parents[1] / "src" / "sustaincheck"
CONCRETE = {
    "sustaincheck.embeddings.embedder",
    "sustaincheck.ingestion.chunker",
    "sustaincheck.llm.gemini",
    "sustaincheck.reranking.cross_encoder",
    "sustaincheck.store.chroma_store",
}


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
        elif isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
    return names


def test_only_factory_imports_concrete_components():
    offenders = [
        f"{p.relative_to(SRC)} imports {m}"
        for p in sorted(SRC.rglob("*.py"))
        if p.name != "factory.py"
        for m in sorted(_imported_modules(p) & CONCRETE)
    ]
    assert offenders == []


@pytest.mark.parametrize(
    ("protocol", "cls"),
    [
        (interfaces.Embedder, SentenceTransformerEmbedder),
        (interfaces.VectorStore, ChromaVectorStore),
        (interfaces.Reranker, CrossEncoderReranker),
        (interfaces.Chunker, DocumentChunker),
        (interfaces.LLMClient, GeminiLLM),
    ],
)
def test_concrete_class_has_its_protocol_members(protocol, cls):
    members = {n for n in vars(protocol) if not n.startswith("_")}
    assert members and members <= set(dir(cls))


def test_test_doubles_satisfy_the_protocols(
    fake_embedder, fake_reranker, store, word_tokenizer, scripted_llm
):
    assert isinstance(fake_embedder, interfaces.Embedder)
    assert isinstance(fake_reranker, interfaces.Reranker)
    assert isinstance(store, interfaces.VectorStore)
    assert isinstance(scripted_llm(), interfaces.LLMClient)
    assert isinstance(DocumentChunker(word_tokenizer), interfaces.Chunker)
