from pathlib import Path

import git
import pytest

from sphinx_versioned.build import BuildConfig, VersionedDocs
from sphinx_versioned.versions import BuiltVersions, GitVersions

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
        "quite": True,
        "verbose": False,
    }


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
    assert docs._additional_args == ("-Q", "-vv")
    assert not any(docs.output_dir.iterdir())


def test_build_reads_current_options(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    _, options = project
    docs = VersionedDocs(options, debug=True)
    docs.config["prebuild_branches"] = True
    docs.config["quite"] = False
    docs.config["verbose"] = True
    calls: list[tuple[str, ...]] = []

    def build(argv: tuple[str, ...]) -> int:
        calls.append(argv[2:])
        return 0

    monkeypatch.setattr("sphinx_versioned.build.build_main", build)
    docs.prebuild()
    assert calls == [("-vv",)]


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
