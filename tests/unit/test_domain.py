from energy_engine.domain.models.attribute import AttributeValue
from energy_engine.domain.models.provenance import Provenance

def test_attribute_keeps_unknown_value_explicit():
    value = AttributeValue(canonical_name="beta_voc", value=None, unit="1/K")
    assert value.value is None
    assert value.verification_status == "UNVERIFIED"

def test_provenance_records_page_and_method():
    source = Provenance(source_file="panel.pdf", page_number=2, extraction_method="pdf_text")
    assert source.page_number == 2