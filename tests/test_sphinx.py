from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from sphinx.cmd.build import build_main

from sphinx_versioned.lib import sphinx_environment
from sphinx_versioned.sphinx_ import EventHandlers
from sphinx_versioned.versions import BuiltVersions, PseudoBranch


def build_docs(tmp_path: Path, builder: str = "html", config: str = "") -> Path:
    source = tmp_path / "docs"
    source.mkdir(exist_ok=True)
    (source / "conf.py").write_text(f"project = 'Example'\n{config}")
    (source / "index.rst").write_text("Example\n=======\n")
    output = tmp_path / "out"
    handlers = EventHandlers("main", BuiltVersions([PseudoBranch("main")]))

    with sphinx_environment(handlers):
        assert build_main(["-q", "-W", "-b", builder, str(source), str(output)]) == 0

    return output


def test_template_precedence(tmp_path: Path) -> None:
    templates = tmp_path / "docs" / "custom"
    templates.mkdir(parents=True)

    (templates / "versions.html").write_text("Conflicting selector")
    (templates / "project.html").write_text("Project sidebar")

    output = build_docs(
        tmp_path,
        config="templates_path = ['custom']\nhtml_sidebars = {'**': ['project.html']}",
    )
    page = (output / "index.html").read_text()

    assert "Project sidebar" in page
    assert "Conflicting selector" not in page
    label = BeautifulSoup(page, "html.parser").select_one("details.rst-versions > summary .svd-version-label")
    assert label and label.get_text(strip=True) == "main"


@pytest.mark.parametrize("theme", ["alabaster", "sphinx_rtd_theme"])
def test_theme_assets(tmp_path: Path, theme: str) -> None:
    if theme == "sphinx_rtd_theme":
        pytest.importorskip("sphinx_rtd_theme")

    output = build_docs(tmp_path, config=f"html_theme = {theme!r}")
    page = BeautifulSoup((output / "index.html").read_text(), "html.parser")
    static = output / "_static"

    assert page.select_one('link[href*="_rst_properties.css"]')
    assert (static / "_rst_properties.css").is_file()

    assert page.select_one('details.rst-versions a[aria-current="true"]').get_text() == "main"
    assert not page.select_one('script[src*="_rtd_versions.js"]')
    assert not (static / "fontawesome-webfont.woff").exists()

    badge_css = page.select_one('link[href*="badge_only.css"]')
    assert bool(badge_css) == (theme == "alabaster")
    assert (static / "badge_only.css").is_file() == (theme == "alabaster")
    if badge_css:
        assert badge_css.find_next("link", href=lambda href: href and "_rst_properties.css" in href)


def test_text_build(tmp_path: Path) -> None:
    output = build_docs(tmp_path, builder="text")
    assert "Example" in (output / "index.txt").read_text()
    assert not (output / "_static").exists()
