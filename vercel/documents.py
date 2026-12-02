import csv
import io

from pypdf import PdfReader


def load_pages(filename, data):
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if suffix == "pdf":
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for number, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append((text, number))
        return pages

    text = data.decode("utf-8-sig", errors="replace")

    if suffix == "csv":
        rows = list(csv.reader(io.StringIO(text)))
        text = "\n".join(" | ".join(row) for row in rows if row)

    return [(text, None)] if text.strip() else []


def split_text(text, size=1000, overlap=200):
    text = text.strip()
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = max(text.rfind("\n\n", start, end), text.rfind(". ", start, end))
            if cut > start + size // 2:
                end = cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks
