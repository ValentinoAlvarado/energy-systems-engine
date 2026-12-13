from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_integrated_system_designer_renders_without_user_data():
    repository_root = Path(__file__).resolve().parents[2]
    app_path = repository_root / "apps" / "web" / "app.py"
    app = AppTest.from_file(app_path, default_timeout=60).run()

    assert len(app.exception) == 0
    assert any("Diseñador de sistema" in item.value for item in app.header)
    assert any("Cómo usar el diseñador" in item.label for item in app.expander)
