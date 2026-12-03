import fitz

def inspect_pdf(content: bytes, filename: str) -> dict:
    pages = []
    with fitz.open(stream=content, filetype="pdf") as doc:
        for index, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            pages.append({"page_number": index, "text": text, "requires_ocr": not bool(text)})
    return {"file_name": filename, "page_count": len(pages), "pages": pages}