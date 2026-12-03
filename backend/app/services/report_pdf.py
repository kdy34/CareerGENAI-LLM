"""PDF report for an analysis (reportlab Platypus, Unicode font)."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.api import AnalysisOut

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
INK = colors.HexColor("#0f172a")
MUTED = colors.HexColor("#475569")
ACCENT = colors.HexColor("#4f46e5")
LINE = colors.HexColor("#e2e8f0")

SOURCE_LABEL = {
    "role_profile": "Role profile",
    "job_posting": "Pasted job posting",
    "ai_inferred": "AI-inferred role requirements",
    "none": "No requirements found",
}


@lru_cache
def _fonts() -> tuple[str, str]:
    pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    return "DejaVu", "DejaVu-Bold"


def _styles() -> dict[str, ParagraphStyle]:
    regular, bold = _fonts()
    return {
        "title": ParagraphStyle("title", fontName=bold, fontSize=18, leading=22, textColor=INK),
        "meta": ParagraphStyle("meta", fontName=regular, fontSize=9, leading=12, textColor=MUTED),
        "h2": ParagraphStyle(
            "h2",
            fontName=bold,
            fontSize=12.5,
            leading=16,
            textColor=INK,
            spaceBefore=14,
            spaceAfter=6,
        ),
        "h3": ParagraphStyle(
            "h3",
            fontName=bold,
            fontSize=10.5,
            leading=14,
            textColor=INK,
            spaceBefore=6,
            spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "body", fontName=regular, fontSize=10, leading=14, textColor=INK, alignment=TA_LEFT
        ),
        "small": ParagraphStyle(
            "small", fontName=regular, fontSize=8.5, leading=11.5, textColor=MUTED
        ),
        "score": ParagraphStyle("score", fontName=bold, fontSize=24, leading=28, textColor=ACCENT),
        "warn": ParagraphStyle(
            "warn", fontName=regular, fontSize=9, leading=12, textColor=colors.HexColor("#92400e")
        ),
    }


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def _bullets(items: list[str], style: ParagraphStyle) -> ListFlowable:
    return ListFlowable(
        [ListItem(_p(i, style), leftIndent=10) for i in items],
        bulletType="bullet",
        start="•",
        leftIndent=12,
        bulletFontSize=8,
    )


def build_report(analysis: AnalysisOut) -> bytes:
    s = _styles()
    r = analysis.result
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=f"CareerGENAI report – {analysis.target_role}",
        author="CareerGENAI",
    )
    story: list[object] = [
        _p("CareerGENAI – Skill-gap report", s["title"]),
        Spacer(1, 4),
        _p(
            f"Target: {analysis.target_role}  ·  Requirements: "
            f"{SOURCE_LABEL[analysis.requirements_source]}  ·  "
            f"Created {analysis.created_at:%Y-%m-%d}",
            s["meta"],
        ),
        Spacer(1, 10),
    ]

    score_table = Table(
        [[_p(f"{analysis.score}/100", s["score"]), _p(r.summary, s["body"])]],
        colWidths=[4.4 * cm, None],
    )
    score_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#eef2ff")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(score_table)
    for warning in r.warnings:
        story += [Spacer(1, 4), _p(f"Note: {warning}", s["warn"])]
    relevant = [m for m in r.matched if m.importance != "extra"]
    story.append(_p(f"Skills with evidence ({len(relevant)} relevant)", s["h2"]))
    if relevant:
        rows = [[_p("Skill", s["h3"]), _p("Evidence from your résumé", s["h3"])]]
        for m in relevant:
            label = m.skill + (" (core)" if m.importance == "core" else "")
            evidence = m.evidence if not m.inferred_from else f"via {m.inferred_from}: {m.evidence}"
            rows.append([_p(label, s["body"]), _p(f"“{evidence}”", s["small"])])
        table = Table(rows, colWidths=[4.6 * cm, None], repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(table)
    else:
        story.append(_p("No required skills were evidenced in the résumé.", s["body"]))

    story.append(_p("Gaps", s["h2"]))
    story.append(_p("Core: " + (", ".join(r.missing_core) or "none"), s["body"]))
    story.append(Spacer(1, 3))
    story.append(_p("Nice-to-have: " + (", ".join(r.missing_nice) or "none"), s["body"]))

    if r.bullets:
        story.append(_p("Résumé bullet improvements", s["h2"]))
        for b in r.bullets:
            story.append(
                KeepTogether(
                    [
                        _p(f"Before: {b.original}", s["small"]),
                        _p(f"After: {b.improved}", s["body"]),
                        _p(b.reason, s["small"]),
                        Spacer(1, 6),
                    ]
                )
            )

    story.append(_p("Learning roadmap", s["h2"]))
    for phase in r.roadmap:
        story.append(
            KeepTogether(
                [
                    _p(f"Phase {phase.phase} · {phase.title} · ~{phase.weeks} weeks", s["h3"]),
                    _p(phase.goal, s["body"]),
                    _bullets(phase.actions, s["body"]),
                ]
            )
        )

    story.append(_p("Portfolio project ideas", s["h2"]))
    for project in r.projects:
        story.append(
            KeepTogether(
                [
                    _p(f"{project.title} · {project.difficulty} · ~{project.weeks} weeks", s["h3"]),
                    _p(project.description, s["body"]),
                    _p("Skills: " + ", ".join(project.skills), s["small"]),
                    Spacer(1, 4),
                ]
            )
        )

    story += [
        Spacer(1, 14),
        _p(
            f"Generated by CareerGENAI ({analysis.model}, {analysis.prompt_version}). "
            f"Guidance only — "
            f"verify suggestions before using them. This analysis expires on "
            f"{analysis.expires_at:%Y-%m-%d}.",
            s["small"],
        ),
    ]
    doc.build(story)
    return buf.getvalue()
