import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import git
import pytest
from bs4 import BeautifulSoup
from sphinx.cmd.build import build_main

from sphinx_versioned.lib import sphinx_environment
from sphinx_versioned.sphinx_ import EventHandlers
from sphinx_versioned.versions import BuiltVersions, Version


def build_docs(tmp_path: Path, builder: str = "html", config: str = "") -> Path:
    source = tmp_path / "docs"
    source.mkdir(exist_ok=True)
    (source / "conf.py").write_text(f"project = 'Example'\n{config}")
    (source / "index.rst").write_text("Example\n=======\n")
    output = tmp_path / "out"
    handlers = EventHandlers("main", BuiltVersions([Version("main", "refs/heads/main", "branch")]))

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


@pytest.mark.parametrize("configured", [False, True])
@pytest.mark.parametrize("included", [False, True])
def test_pydata_switcher(tmp_path: Path, configured: bool, included: bool) -> None:
    pytest.importorskip("pydata_sphinx_theme")
    options: dict[str, object] = {"check_switcher": False}

    if configured:
        options["switcher"] = {"json_url": "_static/versions.json", "version_match": "main"}
        options["show_version_warning_banner"] = True

    if included:
        options["navbar_start"] = ["version-switcher"]

    output = build_docs(
        tmp_path,
        config=f"html_theme = 'pydata_sphinx_theme'\nhtml_theme_options = {options!r}",
    )
    page = BeautifulSoup((output / "index.html").read_text(), "html.parser")

    # PyData also populates native menus when only the warning banner is enabled.
    assert not page.select("details.svd-pydata .version-switcher__menu")

    for slot in (".navbar-header-items__end", ".sidebar-header-items__end"):
        assert len(page.select(f"{slot} details.svd-pydata")) == int(not (configured and included))


def build_theme_revisions(tmp_path: Path, theme: str, floating: bool) -> Path:
    config = f"html_theme = {theme!r}"
    if theme == "pydata_sphinx_theme":
        config += "\ntemplates_path = ['custom']\nhtml_theme_options = {'navbar_end': ['project.html']}"
    elif theme == "sphinx_immaterial":
        config += "\nextensions = ['sphinx_immaterial']\nhtml_theme_options = {'font': False}"

    # Isolate theme extensions that patch Sphinx globally, including Immaterial.
    repo = git.Repo.init(tmp_path, initial_branch="main")
    source = tmp_path / "docs"
    (source / "guide").mkdir(parents=True)
    (source / "index.rst").write_text("Example\n=======\n")
    (source / "guide" / "nested.rst").write_text(":orphan:\n\nNested\n======\n")
    (source / "conf.py").write_text("project = 'Example'\nhtml_theme = 'traditional'\n")

    repo.index.add(["docs"])
    repo.index.commit("Original theme")
    repo.create_head("fix/#1&2")
    (source / "conf.py").write_text(f"project = 'Example'\n{config}\n")

    if theme == "pydata_sphinx_theme":
        (source / "custom").mkdir()
        (source / "custom/project.html").write_text("Project navigation")

    repo.index.add(["docs"])
    repo.index.commit("Change theme")

    command = [sys.executable, "-m", "sphinx_versioned"]
    if floating:
        command.append("--floating-badge")

    subprocess.run(command, cwd=tmp_path, check=True)

    return source / "_build"


@pytest.mark.parametrize(
    "theme, parent",
    [
        ("alabaster", ".sphinxsidebar"),
        ("sphinx_rtd_theme", "body > .injected"),
        ("pydata_sphinx_theme", ".navbar-header-items__end"),
        ("sphinx_book_theme", ".bd-sidebar-primary"),
        ("furo", ".sidebar-drawer"),
        ("shibuya", "#rside"),
        ("sphinx_immaterial", ".md-container"),
        ("sphinxawesome_theme", "aside"),
        ("traditional", ""),
    ],
)
@pytest.mark.parametrize("floating", [False, True])
def test_theme_assets(tmp_path: Path, theme: str, parent: str, floating: bool) -> None:
    if theme not in {"traditional", "alabaster"}:
        pytest.importorskip(theme)

    badge = floating or not parent
    root = build_theme_revisions(tmp_path, theme, floating)
    output = root / "main"

    def read_page(path: Path) -> BeautifulSoup:
        return BeautifulSoup(path.read_text(), "html.parser")

    older = read_page(root / "fix/#1&2/index.html")
    older_label = older.select_one("details .svd-version-label")

    assert older_label is not None
    assert older_label.get_text() == "fix/#1&2"

    if badge:
        assert older.select_one("details.rst-badge")

    index = read_page(output / "index.html")
    nested = read_page(output / "guide/nested.html")
    for directory, page in [(output, index), (output / "guide", nested)]:
        selector = (
            "details.svd-pydata" if theme == "pydata_sphinx_theme" and not badge else "details.rst-versions"
        )
        selectors = page.select(selector)
        if theme == "pydata_sphinx_theme":
            # PyData renders `navbar_end` in both the desktop header and the mobile drawer.
            for slot in (parent, ".sidebar-header-items__end"):
                container = page.select_one(slot)

                assert container is not None

                assert container.get_text().count("Project navigation") == 1
                assert len(container.select("details.svd-pydata")) == int(not badge)

                if not badge:
                    assert container.select_one(".navbar-item:last-child details.svd-pydata .dropdown-menu")

        assert len(selectors) == (2 if theme == "pydata_sphinx_theme" and not badge else 1)
        assert ("rst-badge" in selectors[0]["class"]) == badge

        if not badge:
            assert page.select_one(f"{parent} {selector}")

        links = {a.text: (directory / unquote(a["href"])).resolve() for a in selectors[0].select("a")}
        assert links == {name: root / name / "index.html" for name in ("main", "fix/#1&2")}

    static = output / "_static"
    assert index.select_one('link[href*="_rst_properties.css"]')
    assert (static / "_rst_properties.css").is_file()

    assert index.select_one('details a[aria-current="true"]').get_text() == "main"
    assert not index.select_one('script[src*="_rtd_versions.js"]')
    assert not (static / "fontawesome-webfont.woff").exists()

    badge_css = index.select_one('link[href*="badge_only.css"]')
    needs_badge_css = badge and theme != "sphinx_rtd_theme"
    assert bool(badge_css) == needs_badge_css
    assert (static / "badge_only.css").is_file() == needs_badge_css

    if badge_css:
        assert badge_css.find_next("link", href=lambda href: href and "_rst_properties.css" in href)


def test_text_build(tmp_path: Path) -> None:
    output = build_docs(tmp_path, builder="text")
    assert "Example" in (output / "index.txt").read_text()
    assert not (output / "_static").exists()
