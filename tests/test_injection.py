import os
from pathlib import Path

import pytest
from bs4 import BeautifulSoup as bs

VERSIONS_SUPPOSED = {
    "main": [
        "index.html",
    ],
}
BASEPATH = Path(os.getcwd()) / "docs"
OUTPATH = BASEPATH / "_build"


def test_top_level_index() -> None:
    assert OUTPATH.exists()
    assert (OUTPATH / "index.html").is_file()


@pytest.mark.parametrize("ver, files", VERSIONS_SUPPOSED.items())
def test_existence_of_html_files(ver: str, files: list[str]) -> None:
    assert OUTPATH.exists()
    assert (OUTPATH / ver).exists()

    print(f"exists: {OUTPATH / ver}")

    for file in files:
        assert (OUTPATH / ver / file).is_file()
        print(f"exists: {OUTPATH / ver / file}")


@pytest.mark.parametrize("ver, files", VERSIONS_SUPPOSED.items())
def test_existence_of_files_secondary(ver: str, files: list[str]) -> None:
    check_files = VERSIONS_SUPPOSED["main"]

    # Additional/unnecessary check for mental-sanity
    assert (OUTPATH / ver).exists()

    for check in check_files:
        check_expected_result = check in files
        assert (OUTPATH / ver / check).exists() is check_expected_result


@pytest.mark.parametrize("ver, file", [(x, z) for x, y in VERSIONS_SUPPOSED.items() for z in y])
def test_injected_hyperlinks(ver: str, file: str) -> None:
    assert (OUTPATH / ver / file).is_file()

    data = None
    with open(OUTPATH / ver / file) as f:
        data = f.read()

    soup = bs(data, features="html.parser")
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
            assert ((OUTPATH / ver / file).parent / href).is_file()


@pytest.mark.parametrize("ver, file", [(x, z) for x, y in VERSIONS_SUPPOSED.items() for z in y])
def test_injection_in_index(ver: str, file: str) -> None:
    with open(OUTPATH / ver / file) as f:
        data = f.read()

        assert "injected" in data
        assert "rst-versions" in data
        assert ("rtd-versions" in data) is False
