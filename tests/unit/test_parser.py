from energy_engine.datasheet_parser.pv_parameters import PVParameterExtractor


def test_selects_only_requested_model_column_from_multimodel_table():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "Ficha técnica STC 1000 W/m2 25 °C",
        "tables": [{
            "table_number": 1,
            "table_name": "Model specifications",
            "rows": [
                ["Especificaciones", "CSUN100-36M", "CSUN165-36M", "CSUN200-60M"],
                ["Potencia máxima (Pmax)", "100", "165", "200"],
                ["Tensión de corriente máx. (Imp)", "5.45", "8.71", "6.59"],
                ["Tensión de potencia máx. (Vmp)", "18.35", "18.95", "30.35"],
                ["Corriente de cortocircuito (Isc)", "5.85", "9.15", "6.85"],
                ["Tensión de circuito abierto (Voc)", "22.05", "22.35", "37.75"],
                ["Tolerancia (%)", "±3", None, None],
                ["Peso (Kg)", "10.5", "12.5", "16.5"],
                ["Dimensiones (mm)", "1020x670x30", "1480x670x35", "1250x992x40"],
                ["Máxima tensión del sistema (V)", "1000V", None, None],
                ["Fusible (A)", "15", None, None],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(
        pages,
        source_file="red-solar-csun-series.pdf",
        target_model="CSUN165-36M",
    )
    values = {item.canonical_name: item for item in candidates}

    assert values["pv.maximum_power"].value == 165.0
    assert values["pv.maximum_power_current"].value == 8.71
    assert values["pv.maximum_power_voltage"].value == 18.95
    assert values["pv.short_circuit_current"].value == 9.15
    assert values["pv.open_circuit_voltage"].value == 22.35
    assert values["pv.weight"].value == 12.5
    assert values["pv.dimensions"].value == "1480x670x35"
    assert values["pv.maximum_system_voltage"].value == 1000.0
    assert values["pv.power_tolerance"].value == 3.0

    pmax = values["pv.maximum_power"]
    assert pmax.component_model == "CSUN165-36M"
    assert pmax.provenance.page_number == 1
    assert pmax.provenance.row_label == "Potencia máxima (Pmax)"
    assert pmax.provenance.column_header == "CSUN165-36M"
    assert pmax.verification_status == "UNVERIFIED_CANDIDATE"


def test_never_uses_first_column_when_target_model_is_not_found():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "",
        "tables": [{
            "table_number": 1,
            "table_name": "Model specifications",
            "rows": [
                ["Model", "Model-A100", "Model-B165"],
                ["Pmax", "100", "165"],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(
        pages,
        source_file="multi.pdf",
        target_model="Unknown-Model",
    )
    assert candidates == []


def test_model_discovery_recognizes_spaced_datasheet_headers():
    pages = [
        {
            "page_number": 1,
            "text": "CSUN 100-36M / CSUN 165-36M / CSUN 200-60M",
            "tables": [],
            "requires_ocr": False,
        }
    ]

    models = PVParameterExtractor().find_models(pages)

    assert models == ["CSUN100-36M", "CSUN165-36M", "CSUN200-60M"]
