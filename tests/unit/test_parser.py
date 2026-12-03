from energy_engine.datasheet_parser.text_extractor import TextExtractor

def test_candidate_lines_ignores_empty_lines():
    assert TextExtractor().candidate_lines("Voc = 22 V\n\nIsc = 9 A") == ["Voc = 22 V", "Isc = 9 A"]