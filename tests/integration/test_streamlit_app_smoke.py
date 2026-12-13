from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_starts_on_project_workspace():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=30).run()
    assert len(app.exception) == 0
    assert app.title[0].value == "Solar Energy Systems Engine"
    assert "Proyecto solar" in app.radio[0].options
    assert "Configuración FV" in app.radio[0].options
    assert "Diseño inverso solar" in app.radio[0].options
