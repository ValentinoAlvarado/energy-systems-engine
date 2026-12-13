from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_integrated_system_designer_renders_without_user_data():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60).run()

    assert len(app.exception) == 0
    assert any("Diseñador de sistema" in item.value for item in app.header)
    assert any("Guía rápida" in item.label for item in app.expander)


def test_ng_demo_165_populates_visual_cards_and_parameter_windows():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60).run()

    load_button = next(
        button for button in app.button
        if button.label == "Cargar / restaurar"
    )
    load_button.click().run()

    assert len(app.exception) == 0
    components = app.session_state["ese_components"]
    assert len(components) == 6
    assert components["NG165:PV-MOD-001"]["image_url"]
    component_selectors = [
        item for item in app.selectbox
        if item.label == "Fabricante / modelo"
    ]
    assert len(component_selectors) >= 6
    selected_ids = {item.value for item in component_selectors if item.value}
    assert {
        "NG165:PV-MOD-001",
        "NG165:MPPT-001",
        "NG165:BESS-001",
        "NG165:INV-001",
        "NG165:MTR-AC-001",
        "NG165:DAQ-001",
    } <= selected_ids
    assert any(
        "Rangos de operación y límites documentados" in item.label
        for item in app.expander
    )

    # Simulate a component registered by the earlier version of the app.
    battery = dict(components["NG165:BESS-001"])
    battery["image_status"] = None
    battery["image_caption"] = None
    battery["attributes"] = [
        item for item in battery.get("attributes", [])
        if item.get("name") not in {"battery_voltage_min_v", "battery_voltage_max_v"}
    ]
    components["NG165:BESS-001"] = battery
    app.session_state["ese_components"] = components

    load_button = next(
        button for button in app.button
        if button.label == "Cargar / restaurar"
    )
    load_button.click().run()

    restored_battery = app.session_state["ese_components"]["NG165:BESS-001"]
    assert restored_battery["image_status"] == "EXACT_IMAGE_PENDING"
    assert restored_battery["image_caption"]
    restored_names = {
        item.get("name") for item in restored_battery.get("attributes", [])
    }
    assert {"battery_voltage_min_v", "battery_voltage_max_v"} <= restored_names
