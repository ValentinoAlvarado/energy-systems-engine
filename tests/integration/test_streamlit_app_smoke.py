from streamlit.testing.v1 import AppTest


def test_streamlit_app_starts_on_project_workspace():
    app = AppTest.from_file("apps/web/app.py", default_timeout=30).run()
    assert len(app.exception) == 0
    assert app.title[0].value == "Energy Systems Engine"
    assert any(option.label == "Proyecto" for option in app.radio[0].options)
