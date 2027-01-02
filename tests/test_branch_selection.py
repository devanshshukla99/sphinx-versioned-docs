from pathlib import Path

import pytest
from bs4 import BeautifulSoup as bs

from sphinx_versioned.build import select_versions
from sphinx_versioned.lib import parse_branch_selection
from sphinx_versioned.versions import Version

VERSIONS_SUPPOSED = {
    "v1.0": [
        "index.html",
    ],
    "main": ["index.html", "example.html", "code_ref/api_ref/example2.html"],
}
BASEPATH = Path.cwd() / "docs"
OUTPATH = BASEPATH / "_build"


@pytest.mark.parametrize(
    "branches, select, exclude",
    [
        (None, None, None),
        ("", None, None),
        ("main, |\t+v1.0||-v2.0", ["main", "v1.0"], ["v2.0"]),
        ("main,v1.0", ["main", "v1.0"], []),
        ("-v2.0", [], ["v2.0"]),
        ("main,-v1.0, v2.0", ["main", "v2.0"], ["v1.0"]),
        ("-main,+v1.0, -v2.0", ["v1.0"], ["main", "v2.0"]),
    ],
)
def test_parse_branch_selection(
    branches: str | None,
    select: list[str] | None,
    exclude: list[str] | None,
) -> None:
    parsed_select, parsed_exclude = parse_branch_selection(branches)
    assert parsed_select == select
    assert parsed_exclude == exclude


@pytest.mark.parametrize(
    "branches, expected",
    [
        ("main,v*", ["main", "v1.0", "v2.0"]),
        ("-v2.*", ["v1.0", "main"]),
        ("-v*", ["main"]),
        ("v*,v1.0,main", ["v1.0", "v2.0", "main"]),
        ("main,v*,-v2.0", ["main", "v1.0"]),
        ("-v2.0,main,v*", ["main", "v1.0"]),
        ("main,-main", []),
        ("main,abc123,-abc*,-abc123", ["main"]),
        ("abc123,main", ["abc123", "main"]),
    ],
)
def test_select_versions(branches: str, expected: list[str]) -> None:
    versions = [
        Version("v1.0", "refs/tags/v1.0", "tag"),
        Version("v2.0", "refs/tags/v2.0", "tag"),
        Version("main", "refs/heads/main", "branch"),
    ]
    include, exclude = parse_branch_selection(branches)
    selected = select_versions(versions, include, exclude, force=True)
    assert [version.name for version in selected] == expected


def test_top_level_index() -> None:
    assert OUTPATH.exists()
    assert (OUTPATH / "index.html").is_file()


def test_branch_selection() -> None:
    # v1.0 and main should exist, v2.0/any other shouldn't
    versions_should_exist = list(VERSIONS_SUPPOSED.keys())
    # `versions_should_exist` plus top-level index.html
    versions_should_exist.append("index.html")
    # get files and folders in the outpath
    outpath_glob = OUTPATH.glob("*")
    for filefolder in outpath_glob:
        assert filefolder.name in versions_should_exist


@pytest.mark.parametrize("ver, file", [(x, z) for x, y in VERSIONS_SUPPOSED.items() for z in y])
def test_injected_hyperlinks(ver: str, file: str) -> None:
    page = OUTPATH / ver / file
    assert page.is_file()
    soup = bs(page.read_text(encoding="utf-8"), features="html.parser")
    injected_code = soup.select(".injected")

    # Injected code must exist
    assert injected_code

    for inj in injected_code:
        # All hyper-links in the injected code
        hyperlinks = inj.select("a")
        hyperlinks_text = {x.text for x in hyperlinks}

        # Makesure all versions exist in hyperlinks
        assert set(VERSIONS_SUPPOSED.keys()) == hyperlinks_text
        print(f"Versions found in soup: {hyperlinks_text}")

        # Test hyperlinks
        for link in hyperlinks:
            href = link.get("href")
            assert isinstance(href, str)
            assert (page.parent / href).is_file()
