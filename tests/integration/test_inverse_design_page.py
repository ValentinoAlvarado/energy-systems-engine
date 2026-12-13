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
    component_selectors = [
        item for item in app.selectbox
        if item.label == "Fabricante / modelo"
    ]
    assert len(component_selectors) >= 6
    assert any(
        "Rangos de operación y límites documentados" in item.label
        for item in app.expander
    )
