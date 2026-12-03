import re

class TextExtractor:
    """Conservative text extraction helpers; does not infer absent values."""
    def normalize_whitespace(self, text: str) -> str:
        return re.sub(r"[ \t]+", " ", text).strip()

    def candidate_lines(self, text: str) -> list[str]:
        return [line.strip() for line in text.splitlines() if line.strip()]