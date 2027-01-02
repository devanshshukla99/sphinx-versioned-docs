"""Build the theme gallery from a disposable repository with one branch per theme."""

import argparse
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

from git import Actor, Repo

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "docs" / "examples" / "theme-gallery"
OUTPUT = ROOT / "_build" / "theme-gallery"
EPOCH = "1704067200"  # 2024-01-01 UTC

with (ROOT / "pyproject.toml").open("rb") as config:
    theme_packages = tomllib.load(config)["project"]["optional-dependencies"]["themes"]

# Astropy registers its Sphinx theme under a different name.
THEMES = tuple(
    "bootstrap-astropy" if name == "astropy_sphinx_theme" else name.replace("-", "_")
    for name in theme_packages
)


def create_theme_branches(root: Path) -> None:
    shutil.copytree(FIXTURE, root / "docs")
    author = Actor("Gallery", "gallery@example.org")

    # All branches share one commit. The fixture reads the checked-out branch as its theme.
    with Repo.init(root, initial_branch=THEMES[0]) as repo:
        repo.index.add(["docs"])
        date = f"{EPOCH} +0000"
        commit = repo.index.commit(
            "Sphinx Theme Gallery", author=author, committer=author, author_date=date, commit_date=date
        )

        for theme in THEMES[1:]:
            repo.create_head(theme, commit)


def build_gallery(workspace: Path, *, fail_on_warning: bool = False) -> Path:
    root = workspace / "repo"
    output = workspace / "gallery"
    create_theme_branches(root)

    # The disposable checkout would otherwise import an older installed package
    pythonpath = os.pathsep.join(filter(None, (str(ROOT), os.environ.get("PYTHONPATH"))))

    subprocess.run(
        [
            sys.executable,
            "-m",
            "sphinx_versioned",
            *(["-W"] if fail_on_warning else []),
            "--no-prebuild",
            "--main-branch",
            THEMES[0],
            "--output",
            output,
        ],
        cwd=root,
        env={
            **os.environ,
            "PYTHONPATH": pythonpath,
            "SOURCE_DATE_EPOCH": EPOCH,
            "PYTHONHASHSEED": "0",
            "TZ": "UTC",
        },
        check=True,
    )

    for theme in THEMES:
        # Sphinx caches contain absolute paths to the disposable checkout.
        shutil.rmtree(output / theme / ".doctrees")

    return output


def validate_gallery(output: Path) -> None:
    pages = [source.relative_to(FIXTURE).with_suffix(".html") for source in FIXTURE.rglob("*.rst")]
    for theme in THEMES:
        for page in pages:
            path = output / theme / page
            html = path.read_text(encoding="utf-8")
            prefix = "../" * len(page.parts)

            for branch in THEMES:
                if f'href="{prefix}{branch}/index.html"' not in html:
                    raise RuntimeError(f"Missing link to {branch} in {path}")


def publish_gallery(*, fail_on_warning: bool = False) -> None:
    if OUTPUT.is_symlink() or (OUTPUT.exists() and not OUTPUT.is_dir()):
        raise ValueError(f"Expected a gallery directory: {OUTPUT}")

    if OUTPUT.exists():
        entries = {entry.name for entry in OUTPUT.iterdir()}
        if entries and entries != {*THEMES, "index.html"}:
            raise ValueError(f"Refusing to replace an unrecognized gallery directory: {OUTPUT}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=OUTPUT.parent) as directory:
        workspace = Path(directory)
        staged = build_gallery(workspace, fail_on_warning=fail_on_warning)
        validate_gallery(staged)
        previous = workspace / "previous"
        if OUTPUT.exists():
            OUTPUT.rename(previous)

        try:
            staged.rename(OUTPUT)
        except OSError:
            if previous.exists():
                previous.rename(OUTPUT)

            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-W", "--fail-on-warning", action="store_true", help="Fail on Sphinx warnings.")

    publish_gallery(fail_on_warning=parser.parse_args().fail_on_warning)
