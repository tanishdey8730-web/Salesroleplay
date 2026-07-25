"""PDF score report export."""

from __future__ import annotations

import io

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.services.scoring_service import ScoringService

router = APIRouter(tags=["export"])


@router.get("/sessions/{session_id}/report.pdf")
async def download_pdf(session_id: str, db: AsyncSession = Depends(get_db)):
    service = ScoringService(db)
    score = await service.score(session_id)

    # Minimal PDF without heavy deps (hand-written PDF text stream)
    lines = [
        "AI Sales Roleplay — Performance Report",
        f"Persona: {score['persona_id']}  |  Difficulty: {score['difficulty']}",
        f"Overall: {score['overall']}/100",
        f"Duration: {score['duration_seconds']}s  |  Messages: {score['total_messages']}",
        "",
        f"Communication: {score['communication']}",
        f"Confidence: {score['confidence']}",
        f"Objection Handling: {score['objection_handling']}",
        f"Persuasion: {score['persuasion']}",
        f"Listening: {score['listening_skills']}",
        f"Closing: {score['closing_skills']}",
        f"Professionalism: {score['professionalism']}",
        f"Empathy: {score.get('empathy', 0)}",
        f"Product Knowledge: {score.get('product_knowledge', 0)}",
        f"Rapport: {score.get('rapport_building', 0)}",
        "",
        f"Summary: {score['summary']}",
        "",
        "Strengths:",
        *[f"- {s}" for s in score.get("strengths", [])],
        "",
        "Weaknesses:",
        *[f"- {s}" for s in score.get("weaknesses", [])],
        "",
        "Improvements:",
        *[f"- {s}" for s in score.get("improvements", [])],
    ]
    content = "\n".join(lines)
    # Escape for PDF literal strings
    safe = content.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    # Simple single-page PDF
    stream = f"BT /F1 10 Tf 40 780 Td 14 TL ({safe[:3500]}) Tj ET"
    # Multi-line: split into Tj with T* 
    y_parts = []
    y = 800
    for line in lines[:80]:
        esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        y_parts.append(f"BT /F1 10 Tf 40 {y} Td ({esc[:110]}) Tj ET")
        y -= 14
        if y < 40:
            break
    body = "\n".join(y_parts)
    objects = []
    objects.append("1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n")
    objects.append("2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n")
    objects.append(
        "3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
    )
    objects.append(f"4 0 obj<< /Length {len(body)} >>stream\n{body}\nendstream\nendobj\n")
    objects.append("5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n")

    pdf = ["%PDF-1.4\n"]
    offsets = [0]
    for obj in objects:
        offsets.append(sum(len(x.encode("latin-1", errors="replace")) for x in pdf))
        pdf.append(obj)
    xref_pos = sum(len(x.encode("latin-1", errors="replace")) for x in pdf)
    pdf.append(f"xref\n0 {len(offsets)}\n")
    pdf.append("0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.append(f"{off:010d} 00000 n \n")
    pdf.append(f"trailer<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n")
    raw = "".join(pdf).encode("latin-1", errors="replace")

    return StreamingResponse(
        io.BytesIO(raw),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="score-{session_id[:8]}.pdf"'},
    )
