from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_inverse_design_page_renders_without_user_data():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=45).run()
    app.radio[0].set_value("Diseño inverso solar").run()
    assert len(app.exception) == 0
    assert any("Diseño inverso del sistema fotovoltaico" in item.value for item in app.header)
