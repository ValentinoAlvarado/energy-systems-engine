from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_opens_in_integrated_system_designer():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=45).run()

    assert len(app.exception) == 0
    assert app.title[0].value == "Solar Energy Systems Engine"

    workspace_navigation = next(
        radio for radio in app.radio
        if "Diseñador de sistema" in radio.options
    )
    assert workspace_navigation.options == [
        "Diseñador de sistema",
        "Herramientas avanzadas",
    ]
    assert workspace_navigation.value == "Diseñador de sistema"
    assert any("Diseñador de sistema" in item.value for item in app.header)


def test_advanced_tools_are_available_without_fragmenting_primary_navigation():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=45).run()

    workspace_navigation = next(
        radio for radio in app.radio
        if "Herramientas avanzadas" in radio.options
    )
    workspace_navigation.set_value("Herramientas avanzadas").run()

    assert len(app.exception) == 0
    assert any("Herramienta" in item.label for item in app.selectbox)
    assert any("Proyecto solar" in item.options for item in app.selectbox)
