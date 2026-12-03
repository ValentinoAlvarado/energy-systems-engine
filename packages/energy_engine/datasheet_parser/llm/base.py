from typing import Protocol

class StructuredExtractionAdapter(Protocol):
    def extract_attributes(self, document_text: str, category: str) -> dict:
        """Return candidate attributes with evidence; never certify them."""