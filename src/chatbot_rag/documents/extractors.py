from pathlib import Path

from docx import Document as DocxDocument
from lxml import html as lxml_html
from pypdf import PdfReader

from chatbot_rag.documents.chunking import SourceBlock, normalize_text


class ScannedPdfUnsupported(Exception):
    pass


def extract_document(path: Path, media_type: str) -> list[SourceBlock]:
    if media_type == "application/pdf":
        blocks = [
            SourceBlock(text=normalize_text(page.extract_text() or ""), page=index)
            for index, page in enumerate(PdfReader(path).pages, start=1)
        ]
        if not any(block.text for block in blocks):
            raise ScannedPdfUnsupported("PDF has no selectable text; OCR is not supported")
        return [block for block in blocks if block.text]
    if media_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        document = DocxDocument(path)
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        return [SourceBlock(text=normalize_text(text), page=None)]
    if media_type in {"text/plain", "text/markdown"}:
        return [SourceBlock(text=normalize_text(path.read_text(encoding="utf-8-sig")), page=None)]
    if media_type == "text/html":
        document = lxml_html.fromstring(path.read_text(encoding="utf-8-sig"))
        for hidden in document.xpath("//script|//style|//noscript"):
            hidden.drop_tree()
        return [SourceBlock(text=normalize_text(document.text_content()), page=None)]
    raise ValueError(f"unsupported media type: {media_type}")
