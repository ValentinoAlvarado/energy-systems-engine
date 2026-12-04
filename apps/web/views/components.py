from __future__ import annotations

from apps.web.views.universal_workspace import render_universal_catalog_page


def render_components_page(repository_root=None) -> None:
    """Backward-compatible entry point for the manufacturer-neutral catalog."""
    render_universal_catalog_page()
