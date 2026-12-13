from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_integrated_system_designer_renders_without_user_data():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60).run()

    assert len(app.exception) == 0
    assert any("Diseñador de sistema" in item.value for item in app.header)
    assert any("Guía rápida" in item.label for item in app.expander)


def test_manual_input_unit_tracks_variable_and_clears_previous_value():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60).run()

    app.selectbox(key="inverse_add_variable").select(
        "Potencia AC de carga · ac_load_power_w"
    )
    app.run()

    assert any(item.value == "**W**" for item in app.markdown)
    assert "Valor numérico (W)" in app.text_input(key="inverse_add_raw_value").label

    app.text_input(key="inverse_add_raw_value").set_value("90")
    app.run()
    app.selectbox(key="inverse_add_variable").select(
        "Temperatura ambiente · ambient_temperature_c"
    )
    app.run()

    assert any(item.value == "**°C**" for item in app.markdown)
    assert "Valor numérico (°C)" in app.text_input(key="inverse_add_raw_value").label
    assert app.text_input(key="inverse_add_raw_value").value == ""
