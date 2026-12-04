from energy_engine.datasheet_parser.universal_reader import read_universal_document


def test_case_sensitive_prefixes_and_celsius_offset_are_normalised_correctly():
    result = read_universal_document(
        "equipment.txt",
        b"Large rated power: 1 MW\nSmall signal power: 1 mW\nCell temperature: 25 C\n",
    )
    by_label = {item["label_original"]: item for item in result["attribute_candidates"]}
    assert by_label["Large rated power"]["value_si"] == 1_000_000
    assert by_label["Large rated power"]["unit_si"] == "W"
    assert by_label["Small signal power"]["value_si"] == 0.001
    # Bare C is not interpreted as degrees Celsius without an explicit unit token.
    assert by_label["Cell temperature"]["unit_si"] is None
