class NoopExtractionAdapter:
    """Safe default until an LLM provider and review workflow are configured."""
    def extract_attributes(self, document_text: str, category: str) -> dict:
        return {"status": "NOT_CONFIGURED", "category": category, "attributes": {}}