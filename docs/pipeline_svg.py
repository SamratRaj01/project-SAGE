# Regenerates docs/pipeline.svg: python docs/pipeline_svg.py
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1240, 660
INK, MUTED, LINE, GHOST = "#1f2328", "#59636e", "#57606a", "#8c959f"
LLM_FILL, BOX_FILL = "#fff4d6", "#f6f8fa"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

out: list[str] = []


def text(x, y, s, size=11, weight="normal", fill=INK, anchor="start"):
    out.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}">{escape(s)}</text>'
    )


def box(x, y, w, h, lines, planned=False, llm=False, rx=8):
    dash = ' stroke-dasharray="6 4"' if planned else ""
    stroke = GHOST if planned else INK
    fill = LLM_FILL if llm else ("#ffffff" if planned else BOX_FILL)
    out.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.5"{dash}/>'
    )
    cx = x + w / 2
    top = y + h / 2 - (len(lines) - 1) * 8 + 4
    for i, s in enumerate(lines):
        if i == 0:
            text(cx, top, s, 13, "600", INK if not planned else MUTED, "middle")
        else:
            text(cx, top + i * 16, s, 11, fill=MUTED, anchor="middle")


def path(points, planned=False, arrow=True):
    d = "M" + " L".join(f"{x} {y}" for x, y in points)
    dash = ' stroke-dasharray="6 4"' if planned else ""
    color = GHOST if planned else LINE
    marker = f' marker-end="url(#{"ghost" if planned else "arrow"})"' if arrow else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.5"{dash}{marker}/>')


def section(x, y, s):
    text(x, y, s, 12, "700", MUTED)


# header + legend
text(40, 44, "SustainCheck · pipeline overview", 20, "700")
text(40, 64, "Status as of Dec 17 2026. Planned stages are dashed and marked *.", 12, fill=MUTED)

lx, ly = 790, 108
section(lx, ly, "LEGEND")
box(lx, ly + 14, 44, 22, [""], rx=5)
text(lx + 56, ly + 30, "built", 12)
box(lx, ly + 46, 44, 22, [""], planned=True, rx=5)
text(lx + 56, ly + 62, "planned (*)", 12)
box(lx, ly + 78, 44, 22, [""], llm=True, rx=5)
text(lx + 56, ly + 94, "LLM call", 12)
section(lx, ly + 140, "RULES")
for i, s in enumerate(
    [
        "The LLM only finds claims and judges meaning.",
        "Code compares numbers and dates and checks",
        "that each quote exists in the source.",
        "No evidence  →  No source found.",
    ]
):
    text(lx, ly + 162 + i * 18, s, 12, fill=INK)

# 1 · build library
COLS = [40, 210, 380, 550, 720, 890, 1060]
BW, BH = 140, 70
ay = 100
section(40, ay - 12, "1 · BUILD LIBRARY  ·  runs when a report changes")
box(COLS[0], ay, BW, BH, ["Report PDF", "data/raw"])
box(COLS[1], ay, BW, BH, ["Parse", "Docling document", "JSON cached"])
box(COLS[2], ay, BW, BH, ["Chunk", "Docling Hybrid", "≤256 Qwen3 tokens"])
box(COLS[3], ay, BW, BH, ["Embed", "Qwen3 · header + body"])
for a, b in zip(COLS[:3], COLS[1:4], strict=True):
    path([(a + BW, ay + BH / 2), (b - 4, ay + BH / 2)])

# report library (shared)
fy, fh = 222, 112
out.append(
    f'<rect x="190" y="{fy}" width="520" height="{fh}" rx="12" fill="none" '
    f'stroke="{GHOST}" stroke-width="1"/>'
)
text(450, fy + 52, "REPORT LIBRARY", 12, "700", MUTED, "middle")
text(450, fy + 70, "shared by both pipelines", 11, fill=MUTED, anchor="middle")
iy = fy + 22
box(COLS[1], iy, BW, BH, ["Fact vectors", "label: value lines", "Chroma · cosine"])
box(COLS[3], iy, BW, BH, ["Chunk vectors", "Chroma · cosine", "data/vector_db"])
path([(COLS[3] + 70, ay + BH), (COLS[3] + 70, iy - 4)])
text(COLS[3] + 78, ay + BH + 30, "vectors + metadata", 11, fill=MUTED)
path(
    [
        (COLS[3], ay + BH - 8),
        (COLS[3] - 14, ay + BH - 8),
        (COLS[3] - 14, iy - 10),
        (COLS[1] + 70, iy - 10),
        (COLS[1] + 70, iy - 4),
    ]
)
text(COLS[1] + 78, fy - 8, "facts found in chunks", 11, fill=MUTED)
# report identity goes into every chunk's header
box(COLS[0], iy, BW, BH, ["Report info", "config/reports.yaml", "name · title · date"])
path(
    [
        (COLS[0] + 70, iy),
        (COLS[0] + 70, ay + BH + 12),
        (COLS[2] + 70, ay + BH + 12),
        (COLS[2] + 70, ay + BH + 4),
    ]
)

# 2 · check a draft
by = 400
section(40, by - 12, "2 · CHECK A DRAFT  ·  per request")
box(COLS[0], by, BW, BH, ["Draft", "text file"])
box(COLS[1], by, BW, BH, ["Screen input", "hidden chars · length", "injection*"])
box(
    COLS[2],
    by,
    BW,
    BH,
    ["Extract claims", "Gemini Flash-Lite", "strict JSON"],
    llm=True,
)
box(COLS[3], by, BW, BH, ["Find evidence", "passages + facts", "MiniLM rerank"])
box(
    COLS[4],
    by,
    BW,
    BH,
    ["Judge claim", "Gemini · one call", "per claim"],
    llm=True,
)
box(COLS[5], by, BW, BH, ["Verify in code", "numbers · dates", "quotes exist"])
box(COLS[6], by, BW, BH, ["Verdict", "Holds up · Needs a fix", "No source found"])
for a, b in zip(COLS[:-1], COLS[1:], strict=True):
    path([(a + BW, by + BH / 2), (b - 4, by + BH / 2)])

# evidence <-> library
ex = COLS[3] + 70
path([(ex - 20, by), (ex - 20, iy + BH + 4)])
path([(ex + 20, iy + BH), (ex + 20, by - 4)])
text(ex + 28, by - 32, "query vector ↑", 11, fill=MUTED)
text(ex + 28, by - 16, "top-k chunks ↓", 11, fill=MUTED)
path(
    [(COLS[1] + 70, iy + BH), (COLS[1] + 70, 362), (ex - 50, 362), (ex - 50, by - 4)],
)
text(COLS[1] + 78, 356, "top-k facts", 11, fill=MUTED)

# 3 · serve
cy = 540
section(40, cy - 12, "3 · SERVE  ·  long-running, model loaded once")
box(COLS[0], cy, BW, BH, ["Web UI", "React · draft check", "search · ask"])
out.append(
    f'<rect x="{COLS[2]}" y="{cy}" width="{COLS[5] + BW - COLS[2]}" height="{BH + 16}" rx="8" '
    f'fill="{BOX_FILL}" stroke="{INK}" stroke-width="1.5"/>'
)
text(
    (COLS[2] + COLS[5] + BW) / 2,
    cy + BH + 6,
    "FastAPI · sustaincheck serve",
    13,
    "600",
    anchor="middle",
)
chip_y, chip_h = cy + 12, 34
box(COLS[2] + 5, chip_y, 130, chip_h, ["POST /api/check"], rx=6)
box(COLS[3] + 5, chip_y, 130, chip_h, ["POST /api/search"], rx=6)
box(COLS[4] + 5, chip_y, 130, chip_h, ["GET /api/health"], rx=6)
box(COLS[5] + 5, chip_y, 130, chip_h, ["POST /api/ask"], rx=6)
text(
    COLS[2],
    cy + BH + 36,
    "ask: retrieve passages → Gemini answer with quotes → quotes and numbers checked in code",
    11,
    fill=MUTED,
)

path([(COLS[0] + BW, cy + BH / 2), (COLS[2] - 4, cy + BH / 2)])
mid = (COLS[0] + BW + COLS[2]) / 2
text(mid, cy + BH / 2 - 8, "HTTP · JSON · /api", 11, fill=MUTED, anchor="middle")

path([(COLS[3] + 70, chip_y), (COLS[3] + 70, by + BH + 4)])
text(COLS[3] + 78, by + BH + 30, "retriever.search()", 11, fill=MUTED)

gy = 500
path([(COLS[2] + 70, chip_y), (COLS[2] + 70, gy), (COLS[0] + 70, gy), (COLS[0] + 70, by + BH + 4)])
text(COLS[0] + 78, gy - 6, "draft text", 11, fill=MUTED)

rx_ = COLS[6] + 70
path([(rx_, by + BH), (rx_, cy + 40), (COLS[5] + BW + 4, cy + 40)])
text(rx_ - 8, cy - 8, "verdicts + sources + rewrites", 11, fill=MUTED, anchor="end")

ARIA = (
    "SustainCheck pipeline: reports are parsed, chunked and embedded into a shared library; "
    "drafts are screened, claims extracted by an LLM, evidence retrieved from the library, "
    "judged by an LLM, verified in code, and served through a FastAPI app to a React web UI, "
    "which also answers questions from the reports with quotes checked in code."
)


def marker(id_: str, color: str) -> str:
    return (
        f'<marker id="{id_}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        f'markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0 0 L10 5 L0 10 z" fill="{color}"/></marker>'
    )


svg = "\n".join(
    [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
        f'height="{H}" role="img" aria-label="{ARIA}" font-family="{FONT}">',
        "<title>SustainCheck pipeline overview</title>",
        f"<defs>\n{marker('arrow', LINE)}\n{marker('ghost', GHOST)}\n</defs>",
        f'<rect width="{W}" height="{H}" rx="12" fill="#ffffff"/>',
        *out,
        "</svg>\n",
    ]
)
Path(__file__).with_name("pipeline.svg").write_text(svg)
