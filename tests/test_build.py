import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urljoin

import git
import pytest
from bs4 import BeautifulSoup
from sphinx import application, config
from sphinx.cmd.build import build_main
from typer.testing import CliRunner

from sphinx_versioned import __version__
from sphinx_versioned.build import BuildConfig, VersionedDocs, select_versions
from sphinx_versioned.cli import app, show_version
from sphinx_versioned.lib import ConfigInject
from sphinx_versioned.sphinx_ import PACKAGE_DIR
from sphinx_versioned.versions import BuiltVersions, GitVersions, Version

Project = tuple[git.Repo, BuildConfig]


@pytest.fixture
def project(tmp_path: Path) -> Project:
    repo = git.Repo.init(tmp_path, initial_branch="main")

    docs = tmp_path / "docs"
    docs.mkdir()

    (docs / "conf.py").write_text("project = 'Example'\nhtml_theme = 'alabaster'\n")
    (docs / "index.rst").write_text("Example\n=======\n")

    repo.index.add(["docs/conf.py", "docs/index.rst"])
    repo.index.commit("Initial docs")
    repo.create_head("release")

    (docs / "conf.py").write_text("raise RuntimeError('broken docs')\n")

    repo.index.add(["docs/conf.py"])
    repo.index.commit("Broken config")

    return repo, {
        "git_root": tmp_path,
        "local_conf": docs / "conf.py",
        "output_dir": tmp_path / "output",
        "chdir": None,
        "main_branch": "release",
        "select_branches": ["release"],
        "exclude_branches": [],
        "prebuild_branches": False,
        "force_branches": False,
        "quiet": True,
        "verbose": False,
    }


def parse_html(path: Path) -> BeautifulSoup:
    return BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")


def pinned_branch(repo: git.Repo, name: str) -> Version:
    branch = repo.heads[name]
    return Version(name, branch.path, "branch", branch.commit.hexsha)


def assert_build_fails(options: BuildConfig) -> None:
    with pytest.raises(SystemExit) as exc:
        VersionedDocs(options)

    assert exc.value.code == 1


@pytest.mark.usefixtures("project")
@pytest.mark.parametrize("flags", [["-W"], ["--fail-on-warning", "--no-prebuild"]])
def test_fatal_sphinx_warning(tmp_path: Path, flags: list[str]) -> None:
    (tmp_path / "docs/orphan.rst").write_text("Orphan\n======\n")
    args = ["--chdir", str(tmp_path), "--branch", "release", "--main-branch", "release"]
    runner = CliRunner()
    result = runner.invoke(app, [*args, *flags])
    assert result.exit_code != 0, result.output
    assert "[toc.not_included]" in result.output
    assert runner.invoke(app, args).exit_code == 0


def test_strict_prebuild_stops_on_broken_config(project: Project) -> None:
    _, options = project
    options.update(select_branches=["main", "release"], prebuild_branches=True)
    assert_build_fails({**options, "fail_on_warning": True})
    VersionedDocs(options)


def test_version_links(project: Project, tmp_path: Path) -> None:
    repo, options = project

    repo.create_head("feature/docs")
    repo.git.tag("--no-sign", "v1")
    repo.git.checkout("--detach", "main")

    versions = GitVersions(options["git_root"], force_branches=True)
    built = BuiltVersions(versions.all_versions)
    commit = repo.head.commit.hexsha

    assert not (tmp_path / "output").exists()
    assert built.tags == {"v1": "../v1/index.html"}
    assert built.branches == {
        "feature/docs": "../feature/docs/index.html",
        "main": "../main/index.html",
        "release": "../release/index.html",
        commit: f"../{commit}/index.html",
    }


def test_force_rejects_tracked_path(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("release")
    page = tmp_path / "docs" / "index.rst"
    page.write_text("Uncommitted draft\n=================\n")

    assert_build_fails({**options, "force_branches": True, "select_branches": ["docs"]})

    assert page.read_text().startswith("Uncommitted draft")
    assert repo.active_branch.name == "release"
    assert not any((tmp_path / "output").iterdir())


def test_checkout_rejects_option_like_tag(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.update_ref("refs/tags/-f", "release")
    page = tmp_path / "docs" / "index.rst"
    page.write_text("Draft\n=====\n")
    versions = GitVersions(options["git_root"], force_branches=False)

    with pytest.raises(SystemExit) as exc:
        versions.checkout("-f")

    assert exc.value.code == 1
    assert repo.active_branch.name == "main"
    assert page.read_text() == "Draft\n=====\n"


@pytest.mark.parametrize("name", ["-f", "@"])
def test_rejects_unsafe_branch(project: Project, tmp_path: Path, name: str) -> None:
    repo, options = project
    repo.git.update_ref(f"refs/heads/{name}", "HEAD")
    repo.git.symbolic_ref("HEAD", f"refs/heads/{name}")
    page = tmp_path / "docs" / "index.rst"
    page.write_text("Draft\n=====\n")
    versions = GitVersions(options["git_root"], force_branches=False)

    with (
        patch.object(versions, "checkout") as checkout,
        pytest.raises(SystemExit) as exc,
        versions.checked_out(pinned_branch(repo, "release")),
    ):
        pytest.fail("Build started on an unsafe branch")

    assert exc.value.code == 1
    checkout.assert_not_called()
    assert repo.active_branch.name == name
    assert page.read_text() == "Draft\n=====\n"

    repo.git.checkout("main")
    with pytest.raises(SystemExit), versions.checked_out(pinned_branch(repo, name)):
        pytest.fail("Git interpreted an unsafe branch name")

    assert repo.active_branch.name == "main"


@pytest.mark.parametrize("name", ["heads/main", "HEAD", "@"])
def test_build_uses_exact_tag(project: Project, tmp_path: Path, name: str) -> None:
    repo, options = project
    repo.git.update_ref(f"refs/tags/{name}", "release")

    VersionedDocs({**options, "select_branches": [name], "main_branch": name})

    assert (tmp_path / "output" / name / "index.html").is_file()
    assert repo.active_branch.name == "main"


def test_restores_detached_commit_with_matching_branch(project: Project) -> None:
    repo, options = project
    original = repo.heads.release.commit
    repo.git.checkout("--detach", "release")

    repo.create_head(original.hexsha, "main")
    versions = GitVersions(options["git_root"], force_branches=False)

    with versions.checked_out(pinned_branch(repo, "main")):
        assert repo.active_branch.name == "main"

    assert repo.head.is_detached
    assert repo.head.commit == original


@pytest.mark.parametrize("detached", [False, True])
def test_restores_head_after_post_checkout_failure(project: Project, tmp_path: Path, detached: bool) -> None:
    repo, options = project
    if detached:
        repo.git.checkout("--detach", "main")
    original = repo.head.commit

    repo.git.config("core.hooksPath", ".git/hooks")
    hook = tmp_path / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_bytes(b'#!/bin/sh\n[ "$(git branch --show-current)" != release ]\n')
    hook.chmod(0o755)

    assert_build_fails(options)

    assert repo.head.is_detached is detached
    if not detached:
        assert repo.active_branch.name == "main"
    assert repo.head.commit == original
    assert not any((tmp_path / "output").iterdir())


@pytest.mark.parametrize("prebuild", [False, True])
def test_publish_after_checkouts_with_tracked_output(
    project: Project, tmp_path: Path, prebuild: bool
) -> None:
    repo, options = project
    repo.git.checkout("release")
    page = tmp_path / "output" / "release" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text("Old tracked page")
    repo.index.add(["output/release/index.html"])
    repo.index.commit("Track an old build")
    repo.create_head("other")
    repo.git.checkout("main")

    VersionedDocs({**options, "select_branches": ["release", "other"], "prebuild_branches": prebuild})

    assert repo.active_branch.name == "main"
    assert not repo.is_dirty()
    selector = parse_html(page).select_one(".rst-current-version")
    assert selector is not None
    assert selector.get_text(strip=True) == "release"
    assert (tmp_path / "output" / "other" / "index.html").is_file()


@pytest.mark.parametrize("version, prebuild", [("release", True), ("v1", False)])
def test_checkout_preserves_ignored_output(
    project: Project, tmp_path: Path, version: str, prebuild: bool
) -> None:
    repo, options = project
    repo.git.checkout("release")
    page = tmp_path / "output" / "main" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text("Old tracked page")
    repo.index.add(["output/main/index.html"])
    repo.index.commit("Track an old build")
    repo.git.tag("--no-sign", "v1")

    repo.git.checkout("main")
    (tmp_path / ".gitignore").write_text("output/\n")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text("Current build")

    assert_build_fails({**options, "select_branches": [version], "prebuild_branches": prebuild})

    assert repo.active_branch.name == "main"
    assert page.read_text() == "Current build"
    assert not (tmp_path / "output" / version).exists()


def test_editable_install_builds_revision_without_package(project: Project, tmp_path: Path) -> None:
    repo, _ = project
    shutil.copytree(PACKAGE_DIR, tmp_path / "sphinx_versioned", ignore=shutil.ignore_patterns("__pycache__"))
    repo.git.add("sphinx_versioned")
    repo.index.commit("Add the extension only on main")

    # Import from this checkout, as an editable install would.
    subprocess.run(
        [sys.executable, "-B", "-m", "sphinx_versioned", "-b", "release", "-m", "release"],
        cwd=tmp_path,
        check=True,
    )

    output = tmp_path / "docs" / "_build" / "release"
    assert parse_html(output / "index.html").select_one(".rst-versions")
    asset = "_static/_rst_properties.css"
    assert (output / asset).read_bytes() == (PACKAGE_DIR / asset).read_bytes()
    assert repo.active_branch.name == "main"


@pytest.fixture
def clone(project: Project, tmp_path: Path) -> Project:
    source, options = project
    root = tmp_path / "clone"
    options.update(git_root=root, local_conf=root / "docs/conf.py")
    return source.clone(root), options


@pytest.mark.parametrize("force", [False, True])
def test_selects_only_local_branches(clone: Project, force: bool) -> None:
    _, options = clone
    available = GitVersions(options["git_root"], force_branches=force).all_versions

    assert available == [Version("main", "refs/heads/main", "branch")]
    assert select_versions(available, force=force) == available
    assert select_versions(available, ["*"], force=force) == available
    assert not select_versions(available, ["rel*", "release", "origin/release"])


def test_force_builds_remote_branch(clone: Project, tmp_path: Path) -> None:
    repo, options = clone
    assert "release" not in repo.heads

    VersionedDocs({**options, "force_branches": True})

    assert (tmp_path / "output/release/index.html").is_file()
    assert repo.active_branch.name == "main"
    assert "release" not in repo.heads


def test_force_disambiguates_remote_branch(clone: Project, caplog: pytest.LogCaptureFixture) -> None:
    repo, options = clone
    repo.create_remote("other", ".")
    repo.git.update_ref("refs/remotes/other/release", "main")
    options.update(force_branches=True)

    repo.git.config("checkout.defaultRemote", "unmatched")
    assert_build_fails(options)

    assert "Ambiguous remote branch 'release'" in caplog.text
    assert "origin/release" in caplog.text
    assert "other/release" in caplog.text

    repo.git.config("checkout.defaultRemote", "other")
    options.update(select_branches=["release", "origin/release"])
    docs = VersionedDocs(options, debug=True)

    assert docs._versions_to_pre_build == [
        Version("release", "refs/remotes/other/release", "branch", repo.head.commit.hexsha),
        Version("origin/release", "origin/release", "revision", repo.commit("origin/release").hexsha),
    ]


def test_pins_selected_refs_before_prebuild(project: Project) -> None:
    repo, options = project
    repo.create_remote("origin", ".")

    repo.git.update_ref("refs/remotes/origin/release", "main")
    repo.git.update_ref("refs/remotes/origin/stable", "release")

    with repo.git.custom_environment(GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org"):
        repo.git.tag("--no-sign", "-a", "v1", "release", "-m", "Release")

    repo.git.update_ref("refs/tags/blob", "HEAD:docs/index.rst")
    initial = repo.heads.release.commit.hexsha

    options.update(force_branches=True, select_branches=["release", "stable", "v1"], prebuild_branches=True)
    docs = VersionedDocs(options, debug=True)

    # Move both refs to the broken configuration after selection.
    repo.git.update_ref("refs/remotes/origin/stable", "main")
    repo.git.update_ref("refs/tags/v1", "main")
    branches: list[str] = []

    def build(argv: tuple[str, ...]) -> int:
        assert repo.head.commit.hexsha == initial
        branches.append(repo.git.branch("--show-current"))
        return build_main(argv)

    with patch("sphinx_versioned.build.build_main", build):
        docs.prebuild()
        docs.build()

    assert branches == ["release", "", ""] * 2
    assert docs._built_version == [
        Version("release", "refs/heads/release", "branch", initial),
        Version("stable", "refs/remotes/origin/stable", "branch", initial),
        Version("v1", "refs/tags/v1", "tag", initial),
    ]
    assert repo.active_branch.name == "main"


@pytest.mark.parametrize("branch", ["main", "release"])
def test_rejects_moved_local_branch(project: Project, branch: str) -> None:
    repo, options = project
    versions = GitVersions(options["git_root"], force_branches=False)
    pinned = pinned_branch(repo, branch)
    new_commit = repo.index.commit("Advance main")
    repo.git.update_ref(pinned.ref, new_commit.hexsha)

    with pytest.raises(SystemExit), versions.checked_out(pinned):
        pytest.fail("Build started after the branch moved")
    assert repo.active_branch.name == "main"
    assert repo.head.commit == new_commit


def test_deleted_local_branch_is_not_recreated(clone: Project) -> None:
    repo, options = clone
    repo.create_head("release", "origin/release")
    versions = GitVersions(options["git_root"], force_branches=False)
    release = pinned_branch(repo, "release")
    repo.delete_head("release")

    with pytest.raises(SystemExit), versions.checked_out(release):
        pytest.fail("Build started after the branch was deleted")
    assert repo.active_branch.name == "main"
    assert "release" not in repo.heads


def test_active_branch_keeps_uncommitted_docs(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("release")
    (tmp_path / "docs/index.rst").write_text("Local draft\n===========\n")

    VersionedDocs(options)

    assert "Local draft" in (tmp_path / "output/release/index.html").read_text()
    assert repo.active_branch.name == "release"
    assert repo.is_dirty()


def test_force_builds_revision(project: Project, tmp_path: Path) -> None:
    repo, options = project
    # A branch matching the requested commit's full hash points at broken docs
    repo.create_head(repo.heads.release.commit.hexsha, "main")
    options.update(force_branches=True, select_branches=["HEAD~1"], main_branch="HEAD~1")
    VersionedDocs(options)

    assert (tmp_path / "output" / "HEAD~1" / "index.html").is_file()
    assert repo.active_branch.name == "main"


@pytest.mark.parametrize("prebuild", [True, False])
def test_force_pins_previous_checkout(project: Project, prebuild: bool) -> None:
    repo, options = project
    repo.create_head("other", "main")
    repo.git.checkout("release")
    repo.git.checkout("main")
    builds: list[git.Commit] = []

    def build(argv: tuple[str, ...]) -> int:
        builds.append(repo.head.commit)
        return 0

    options.update(force_branches=True, select_branches=["other", "@{-1}"], prebuild_branches=prebuild)
    with patch("sphinx_versioned.build.build_main", build):
        docs = VersionedDocs(options)

    expected = [repo.heads.other.commit, repo.heads.release.commit]
    assert builds == (expected * 2 if prebuild else expected)
    assert [version.name for version in docs._built_version] == ["other", "@{-1}"]
    assert repo.active_branch.name == "main"


def test_force_normalizes_version_links(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("release")
    repo.index.commit("one/a")
    revision = ":/one/."
    options.update(force_branches=True, select_branches=["release", revision], main_branch=revision)
    VersionedDocs(options)

    output = tmp_path / "output"
    page = output / revision / "index.html"
    links = {a.get_text(): a["href"] for a in parse_html(page).select(".rst-other-versions a")}
    assert links == {"release": "../../release/index.html", revision: "../../%3A/one/index.html"}
    assert "url = %3A/one/index.html" in (output / "index.html").read_text()


def test_force_rejects_same_destination(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("release")
    repo.index.commit("one/a")
    repo.index.commit("one")

    assert repo.git.rev_parse(":/one") != repo.git.rev_parse(":/one/.")

    assert_build_fails({**options, "force_branches": True, "select_branches": [":/one", ":/one/."]})

    assert not any((tmp_path / "output").iterdir())


def test_force_rejects_traversal_revision(
    project: Project, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    repo, options = project
    repo.git.checkout("release")
    revision = ":/../../escaped"
    commit = repo.index.commit("../../escaped")
    assert repo.git.rev_parse(revision) == commit.hexsha

    assert_build_fails({**options, "force_branches": True, "select_branches": [revision]})

    assert f"Invalid version directory: {revision}" in caplog.text
    assert not (tmp_path / "escaped").exists()
    assert not any((tmp_path / "output").iterdir())


def create_symlink(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except PermissionError:
        pytest.skip("Creating symlinks requires additional privileges")


@pytest.mark.parametrize("destination", ["output", "output/nested"])
def test_rejects_preexisting_output_symlink(project: Project, tmp_path: Path, destination: str) -> None:
    _, options = project
    external = tmp_path / "external"
    external.mkdir()
    create_symlink(tmp_path / "output", external)

    assert_build_fails({**options, "output_dir": tmp_path / destination})

    assert not any(external.iterdir())


def test_rejects_dangling_output_symlink(project: Project, tmp_path: Path) -> None:
    _, options = project
    external = tmp_path / "missing"
    create_symlink(tmp_path / "output", external)

    assert_build_fails(options)

    assert not external.exists()


def test_rejects_version_symlink_outside_output(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.create_head("feature/guide", "release")
    output = tmp_path / "output"
    output.mkdir()

    create_symlink(output / "feature", tmp_path / "docs")

    assert_build_fails({**options, "select_branches": ["release", "feature/guide"]})

    assert not (output / "release").exists()
    assert not (tmp_path / "docs" / "guide").exists()


@pytest.mark.parametrize("destination", ["index.html", "release/index.html", "release/_static"])
def test_rejects_output_symlinks(project: Project, tmp_path: Path, destination: str) -> None:
    _, options = project
    output = tmp_path / "output"
    (output / "release").mkdir(parents=True)
    external = tmp_path / "external"
    external.mkdir()
    original = external / "index.html"
    original.write_text("Original")
    target = original if destination.endswith("index.html") else external

    create_symlink(output / destination, target)

    assert_build_fails(options)

    assert list(external.iterdir()) == [original]
    assert original.read_text() == "Original"
    assert not (output / "release" / ".buildinfo").exists()


@pytest.mark.parametrize("destination", ["output", "output/release"])
def test_checkout_introduces_output_symlink(project: Project, tmp_path: Path, destination: str) -> None:
    repo, options = project
    repo.git.checkout("release")
    link = tmp_path / destination
    link.parent.mkdir(exist_ok=True)
    external = tmp_path / "external"
    external.mkdir()

    create_symlink(link, external)
    repo.git.add(destination)
    repo.index.commit("Track a symlink on release")
    repo.git.checkout("main")
    assert not link.is_symlink()

    assert_build_fails(options)

    assert not any(external.iterdir())
    assert repo.active_branch.name == "main"


@pytest.mark.parametrize("destination", ["index.html", "release/index.html"])
def test_rechecks_output_before_writing(project: Project, tmp_path: Path, destination: str) -> None:
    repo, options = project
    repo.create_head("other", "release")
    original = tmp_path / "original"
    original.write_text("Original")
    targets: list[Path] = []

    def build(argv: tuple[str, ...]) -> int:
        target = Path(argv[1])
        targets.append(target)
        (target / "index.html").write_text("Generated page")
        if repo.active_branch.name == "other":
            link = tmp_path / "output" / destination
            link.parent.mkdir(exist_ok=True)
            create_symlink(link, original)
        return 0

    with patch("sphinx_versioned.build.build_main", build):
        assert_build_fails({**options, "select_branches": ["release", "other"]})

    assert repo.active_branch.name == "main"
    assert original.read_text() == "Original"
    assert len(targets) == 2
    assert all(not target.exists() for target in targets)


@pytest.mark.parametrize("destination", ["index.html", "release/index.html"])
def test_rejects_hard_link_before_publishing(project: Project, tmp_path: Path, destination: str) -> None:
    _, options = project
    original = tmp_path / "original"
    original.write_text("Original")
    output = tmp_path / "output"
    link = output / destination
    link.parent.mkdir(parents=True)
    link.hardlink_to(original)

    assert_build_fails(options)

    assert original.read_text() == "Original"
    assert not (output / "release" / ".buildinfo").exists()


@pytest.mark.parametrize("alias", ["Release", "Release/guide", "INDEX.HTML"])
def test_rejects_output_alias_before_publishing(
    project: Project, tmp_path: Path, alias: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, options = project
    repo.git.tag("--no-sign", alias, "release")
    output = tmp_path / "output"
    # Simulate case-insensitive directory creation on Linux.
    mkdir = Path.mkdir

    def insensitive_mkdir(path: Path, *args, **kwargs) -> None:
        if path.is_relative_to(output):
            path = output / str(path.relative_to(output)).lower()
        mkdir(path, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", insensitive_mkdir)
    assert_build_fails({**options, "select_branches": ["release", alias]})
    assert not (output / "release" / "index.html").exists()


def test_branch_tag_collision(project: Project, caplog: pytest.LogCaptureFixture) -> None:
    repo, options = project
    repo.git.tag("--no-sign", "release", "main")

    assert_build_fails(options)

    assert "refs/heads/release" in caplog.text
    assert "refs/tags/release" in caplog.text
    assert repo.active_branch.name == "main"

    docs = VersionedDocs({**options, "select_branches": None, "exclude_branches": ["release"]}, debug=True)
    assert [version.name for version in docs._versions_to_pre_build] == ["main"]


@pytest.mark.parametrize("name", ["index.html", "index.html/release"])
def test_redirect_collision(
    project: Project, tmp_path: Path, name: str, caplog: pytest.LogCaptureFixture
) -> None:
    repo, options = project
    repo.create_head(name, "release")
    options["select_branches"] = ["release", name]

    assert_build_fails(options)

    assert "redirect conflicts" in caplog.text
    assert not any((tmp_path / "output").iterdir())

    VersionedDocs({**options, "select_branches": [name]})
    assert (tmp_path / "output" / name / "index.html").is_file()


@pytest.mark.parametrize("names", [["release", "release/index.html"], ["release/index.html", "release"]])
def test_nested_branch_tag_collision(
    project: Project,
    tmp_path: Path,
    names: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    repo, options = project
    repo.git.tag("--no-sign", "release/index.html", "release")

    assert_build_fails({**options, "select_branches": names})

    assert "release contains another selected version" in caplog.text
    assert not any((tmp_path / "output").iterdir())


@pytest.mark.parametrize(
    "first, second, existing",
    [
        ("release", "index.html/release", "index.html"),
        ("index.html/release", "release", "index.html/release/index.html"),
        ("release", "release/docs", "release/index.html"),
        ("release/docs", "release", "release/docs/index.html"),
    ],
)
def test_existing_output_collision(
    project: Project,
    tmp_path: Path,
    first: str,
    second: str,
    existing: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    repo, options = project
    repo.git.tag("--no-sign", "index.html/release", "release")
    repo.git.tag("--no-sign", "release/docs", "release")
    output = tmp_path / "output"
    VersionedDocs({**options, "select_branches": [first]})
    content = (output / existing).read_bytes()

    assert_build_fails({**options, "select_branches": [second]})

    assert str(output / existing.split("/")[0]) in caplog.text
    assert (output / existing).read_bytes() == content
    assert not (output / second / "index.html").is_file()


def test_rebuild_preserves_existing_nested_version(project: Project, tmp_path: Path) -> None:
    _, options = project
    VersionedDocs(options)
    root = tmp_path / "output" / "release"
    # Older builds could publish both release and release/guide.
    nested = root / "guide"
    nested.mkdir()
    (nested / ".buildinfo").touch()
    (nested / "index.html").write_text("Nested version")
    (root / "index.html").write_text("Published release")

    assert_build_fails(options)

    assert (nested / "index.html").read_text() == "Nested version"
    assert (root / "index.html").read_text() == "Published release"


def test_version_labels_are_escaped(project: Project, tmp_path: Path) -> None:
    repo, options = project
    branch = "docs&copy;"
    tag = "v&copy;"
    repo.create_head(branch, "release")
    repo.git.tag("--no-sign", tag, "release")

    VersionedDocs({**options, "select_branches": [branch, tag], "main_branch": branch})

    html = parse_html(tmp_path / "output" / branch / "index.html")

    element = html.select_one(".rst-current-version")
    assert element is not None
    assert branch in element.get_text()
    assert [a.get_text() for a in html.select(".rst-other-versions a")] == [tag, branch]


def test_nested_version_navigation(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("-b", "feature/#123", "release")
    guide = tmp_path / "docs" / "guide"
    guide.mkdir()

    (guide / "start.rst").write_text(":orphan:\n\nStart\n=====\n")

    repo.index.add(["docs/guide/start.rst"])
    repo.index.commit("Add nested page")
    repo.git.tag("--no-sign", "stable/v1", "release")

    versions = ["feature/#123", "stable/v1", "release"]
    VersionedDocs({**options, "select_branches": versions, "main_branch": "feature/#123"})

    output = tmp_path / "output"
    redirect = parse_html(output / "index.html")

    refresh = redirect.select_one('meta[http-equiv="refresh"]')
    assert refresh is not None

    content = refresh["content"]
    assert isinstance(content, str)
    assert content.split("=", 1)[1].strip() == "feature/%23123/index.html"

    for version, filename in [("feature/#123", "guide/start.html"), ("stable/v1", "index.html")]:
        page = output / version / filename
        html = parse_html(page)
        links = {a.get_text(): a["href"] for a in html.select(".rst-other-versions a")}

        for target in versions:
            href = links[target]
            assert isinstance(href, str)
            assert urljoin(page.as_uri(), href) == (output / target / "index.html").as_uri()

        form = html.select_one("#flyout-search-form")
        assert form is not None

        action = form["action"]
        assert isinstance(action, str)
        assert urljoin(page.as_uri(), action) == (output / version / "search.html").as_uri()


def test_debug_build_config(project: Project, tmp_path: Path) -> None:
    _, options = project
    options.pop("main_branch")
    options.pop("chdir")
    options["local_conf"] = str(tmp_path / "docs")
    options["output_dir"] = str(options["output_dir"])
    options["verbose"] = True

    docs = VersionedDocs(options, debug=True)

    assert docs.main_branch == "main"
    assert docs.prebuild_branches is False
    assert docs.local_conf == tmp_path / "docs" / "conf.py"
    assert docs.output_dir == tmp_path / "output"
    assert docs._additional_args == ("-vv",)
    assert not any(docs.output_dir.iterdir())


@pytest.mark.parametrize("git_root", [None, "."])
def test_chdir_build(
    project: Project, tmp_path: Path, git_root: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, options = project
    monkeypatch.chdir(tmp_path.parent)
    options.update(
        {"chdir": tmp_path.name, "git_root": git_root, "local_conf": "docs", "output_dir": "output"}
    )

    docs = VersionedDocs(options)

    assert Path.cwd() == tmp_path.parent
    assert docs.local_conf == tmp_path / "docs" / "conf.py"
    assert (docs.output_dir / "release" / "index.html").is_file()
    assert docs.output_dir == tmp_path / "output"


def test_chdir_removed_during_prebuild(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("-b", "no-docs")
    repo.index.remove(["docs/conf.py", "docs/index.rst"], working_tree=True)
    repo.index.commit("No docs directory")
    repo.git.checkout("release")
    options.update(chdir=tmp_path / "docs", git_root="..", local_conf=".")
    options.update(select_branches=["no-docs", "release"], prebuild_branches=True)

    docs = VersionedDocs(options)

    assert repo.active_branch.name == "release"
    assert [version.name for version in docs._built_version] == ["release"]
    assert (tmp_path / "output" / "release" / "index.html").is_file()


def test_cli_version(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert show_version(False) is False
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["--version", "--chdir", "missing"])
    assert result.exit_code == 0
    assert result.stdout.strip() == f"sphinx-versioned {__version__}"


@pytest.mark.usefixtures("project")
def test_cli_output_creation_error(tmp_path: Path) -> None:
    (tmp_path / "blocked").touch()
    result = CliRunner().invoke(app, ["--chdir", str(tmp_path), "-o", "blocked/site"])
    assert result.exit_code == 2
    assert "--output" in result.output
    assert "Cannot create output directory" in result.output


@pytest.mark.usefixtures("project")
def test_cli_chdir_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path / "docs")
    Path("out").touch()
    Path("docs").touch()

    runner = CliRunner()
    args = ["--chdir", str(tmp_path), "--branch", "release", "--main-branch", "release"]
    paths = ["--output", "out", "--git-root", ".", "--local-conf", "docs"]
    result = runner.invoke(app, [*args, *paths])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "out" / "release" / "index.html").is_file()

    result = runner.invoke(app, [*args, "--local-conf", "missing", "-o", "unused"])
    assert result.exit_code == 2
    assert "--local-conf" in result.output
    assert not (tmp_path / "unused").exists()

    for option in ("--output", "--git-root"):
        result = runner.invoke(app, [*args, option, "docs/conf.py"])
        assert result.exit_code == 2
        assert option in result.output


def test_build_reads_current_options(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    _, options = project
    docs = VersionedDocs(options, debug=True)
    docs.config["prebuild_branches"] = True
    docs.config["verbose"] = True
    calls: list[tuple[str, ...]] = []

    def build(argv: tuple[str, ...]) -> int:
        calls.append(argv[2:])
        return 0

    monkeypatch.setattr("sphinx_versioned.build.build_main", build)
    docs.prebuild()
    assert calls == [("-vv",)]


def test_config_injection() -> None:
    extensions = ["sphinx.ext.autodoc"]
    injected = ConfigInject(config={"extensions": extensions}, overrides={})
    assert injected.extensions == ["sphinx.ext.autodoc", "sphinx_versioned.sphinx_"]
    assert extensions == ["sphinx.ext.autodoc"]
    configured = ConfigInject({"extensions": injected.extensions})
    assert configured.extensions.count("sphinx_versioned.sphinx_") == 1


def test_repeated_builds_restore_state(project: Project, tmp_path: Path) -> None:
    repo, options = project
    repo.git.checkout("release")

    def sphinx_state() -> tuple[object, ...]:
        return (
            vars(application)["Config"],
            config.Config,
            getattr(application.Sphinx, "add_stylesheet", None),
        )

    original = sphinx_state()

    def check_restored() -> None:
        assert repo.active_branch.name == "release"
        assert sphinx_state() == original
        assert not hasattr(ConfigInject, "versioned_handlers")

    with pytest.raises(SystemExit):
        VersionedDocs(
            {
                **options,
                "select_branches": ["main"],
                "floating_badge": True,
                "sphinx_compatibility": True,
            }
        )

    check_restored()
    page = tmp_path / "output" / "release" / "index.html"

    badge_options: BuildConfig = {**options, "floating_badge": True}
    for build_options, expect_badge in [(badge_options, True), (options, False)]:
        VersionedDocs(build_options)

        check_restored()

        selector = parse_html(page).select_one(".rst-versions")
        assert selector is not None
        assert ("rst-badge" in selector.get_attribute_list("class")) == expect_badge


def test_detached_prebuild_failure(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, options = project
    repo.git.checkout("--detach", "main")
    original = repo.head.commit
    targets: list[Path] = []

    def build(argv: tuple[str, ...]) -> int:
        target = Path(argv[1])
        targets.append(target)
        asset = target / "readonly"
        asset.write_text("asset")
        asset.chmod(0o444)
        return int(repo.head.commit == original)

    monkeypatch.setattr("sphinx_versioned.build.build_main", build)
    result = VersionedDocs({**options, "select_branches": ["main", "release"], "prebuild_branches": True})

    assert [version.name for version in result._built_version] == ["release"]
    assert repo.head.is_detached
    assert repo.head.commit == original
    assert len(targets) == 3
    assert all(not target.exists() for target in targets)
