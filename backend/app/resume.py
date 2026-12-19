import io
import fitz
from docx import Document
from fastapi import HTTPException, UploadFile

async def extract_resume(file: UploadFile, max_bytes: int) -> str:
    name = (file.filename or "").lower()
    if not name.endswith((".pdf", ".docx")):
        raise HTTPException(415, "Upload a PDF or DOCX file.")
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(413, "File exceeds the upload size limit.")
    try:
        if name.endswith(".pdf"):
            with fitz.open(stream=raw, filetype="pdf") as pdf:
                text = "\n".join(page.get_text() for page in pdf)
        else:
            doc = Document(io.BytesIO(raw))
            text = "\n".join(p.text for p in doc.paragraphs)
            for table in doc.tables:
                text += "\n" + "\n".join(" | ".join(c.text for c in row.cells) for row in table.rows)
    except Exception as exc:
        raise HTTPException(400, "Could not read this document.") from exc
    text = text.strip()
    if len(text) < 80:
        raise HTTPException(400, "Not enough readable text was found in the resume.")
    return text[:30000]
