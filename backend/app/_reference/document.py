from __future__ import annotations

import io
from pathlib import Path

from google.adk.tools import ToolContext


def parse_document(file_path: str, tool_context: ToolContext) -> dict:
    """
    Extract text from a PDF or DOCX file and split it into clauses.
    Returns a list of clause dicts: {index, heading, text}.
    """
    path = Path(file_path)
    if not path.exists():
        return {"success": False, "error": f"File not found: {file_path}"}

    suffix = path.suffix.lower()
    full_text = ""

    try:
        if suffix == ".pdf":
            import pypdf
            reader = pypdf.PdfReader(str(path))
            pages = [page.extract_text() or "" for page in reader.pages]
            full_text = "\n".join(pages)
        elif suffix in (".docx", ".doc"):
            import docx
            doc = docx.Document(str(path))
            full_text = "\n".join(p.text for p in doc.paragraphs)
        else:
            return {"success": False, "error": f"Unsupported file type: {suffix}. Use PDF or DOCX."}
    except Exception as e:
        return {"success": False, "error": f"Failed to read document: {e}"}

    clauses = _split_into_clauses(full_text)
    tool_context.state["document_text"] = full_text[:5000]  # store first 5k chars
    tool_context.state["clauses"] = clauses
    tool_context.state["clause_count"] = len(clauses)
    print(f"[document] extracted {len(clauses)} clauses from {path.name}")
    return {"success": True, "clause_count": len(clauses), "clauses": clauses}


def _split_into_clauses(text: str) -> list[dict]:
    """
    Heuristic clause splitter: splits on numbered/lettered headings or
    paragraph breaks. Falls back to 500-char chunks.
    """
    import re

    # Try to split on common clause patterns: "1.", "1.1", "Section 1", "Article I", "Clause X"
    patterns = [
        r"(?m)^(?:Section|Article|Clause|Exhibit|Schedule)\s+[\dIVXA-Za-z]+",
        r"(?m)^\s*\d+(?:\.\d+)*\.?\s+[A-Z]",  # e.g. "3.1 Liability"
        r"(?m)^\s*[A-Z][A-Z\s]{3,}$",           # ALL CAPS heading
    ]

    splits = []
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            splits.append(m.start())

    if len(splits) >= 3:
        # Deduplicate and sort
        splits = sorted(set(splits))
        clauses = []
        for i, start in enumerate(splits):
            end = splits[i + 1] if i + 1 < len(splits) else len(text)
            chunk = text[start:end].strip()
            if len(chunk) < 20:
                continue
            first_line = chunk.splitlines()[0].strip()
            clauses.append({
                "index": i,
                "heading": first_line[:100],
                "text": chunk[:1000],
            })
        return clauses

    # Fallback: split by double newlines
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    clauses = []
    for i, para in enumerate(paragraphs):
        if len(para) < 30:
            continue
        clauses.append({
            "index": i,
            "heading": para.splitlines()[0].strip()[:80],
            "text": para[:1000],
        })
    return clauses
