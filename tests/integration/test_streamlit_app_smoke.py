from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_starts_on_lightweight_home_workspace():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=30).run()
    assert len(app.exception) == 0
    assert app.title[0].value == "Solar Energy Systems Engine"
    navigation = next(
        radio for radio in app.radio
        if "Proyecto solar" in radio.options
    )
    assert navigation.value == "Inicio"
    assert "Diseño inverso solar" in navigation.options
    assert "Configuración FV" in navigation.options
    assert len(app.button) >= 3
