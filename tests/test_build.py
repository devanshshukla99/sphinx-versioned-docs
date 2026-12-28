from pathlib import Path

import git
import pytest
from bs4 import BeautifulSoup
from sphinx import application, config

from sphinx_versioned.build import BuildConfig, VersionedDocs
from sphinx_versioned.lib import ConfigInject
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


def test_version_links(project: Project) -> None:
    repo, options = project

    repo.create_head("feature/docs")
    repo.git.tag("--no-sign", "v1")
    repo.git.checkout("--detach", "main")

    versions = GitVersions(options["git_root"], force_branches=True)
    built = BuiltVersions(versions.all_versions)
    commit = repo.head.commit.hexsha

    assert not Path(options["output_dir"]).exists()
    assert built.tags == {"v1": "../v1/index.html"}
    assert built.branches == {
        "feature/docs": "../feature/docs/index.html",
        "main": "../main/index.html",
        "release": "../release/index.html",
        commit: f"../{commit}/index.html",
    }


def test_nested_version_navigation(project: Project) -> None:
    repo, options = project
    repo.create_head("feature/docs", "release")
    repo.git.tag("--no-sign", "stable/v1", "release")
    VersionedDocs({**options, "select_branches": ["feature/docs", "stable/v1", "release"]})

    output = Path(options["output_dir"])
    for version in ("feature/docs", "stable/v1"):
        page = output / version / "index.html"
        html = BeautifulSoup(page.read_text(), "html.parser")
        links = {a.get_text(): a["href"] for a in html.select(".rst-other-versions a")}
        for target in ("feature/docs", "stable/v1", "release"):
            href = links[target]
            assert isinstance(href, str)
            assert (page.parent / href).resolve() == output / target / "index.html"


def test_debug_build_config(project: Project) -> None:
    repo, options = project
    options.pop("main_branch")
    options.pop("chdir")
    options["local_conf"] = str(Path(options["local_conf"]).parent)
    options["output_dir"] = str(options["output_dir"])
    options["verbose"] = True

    docs = VersionedDocs(options, debug=True)

    assert docs.main_branch == "main"
    assert docs.prebuild_branches is False
    assert docs.local_conf == Path(repo.working_dir) / "docs" / "conf.py"
    assert docs.output_dir == Path(options["output_dir"])
    assert docs._additional_args == ("-Q", "-vv")
    assert not list(docs.output_dir.iterdir())


@pytest.mark.parametrize("git_root", [None, "."])
def test_chdir_build(project: Project, git_root: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, options = project
    root = Path(repo.working_dir)
    monkeypatch.chdir(root.parent)
    options.update({"chdir": root.name, "git_root": git_root, "local_conf": "docs", "output_dir": "output"})

    docs = VersionedDocs(options)

    assert Path.cwd() == root.parent
    assert docs.local_conf == root / "docs" / "conf.py"
    assert (docs.output_dir / "release" / "index.html").is_file()
    assert docs.output_dir == root / "output"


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


def test_config_injection() -> None:
    extensions = ["sphinx.ext.autodoc"]
    injected = ConfigInject(config={"extensions": extensions}, overrides={})
    assert injected.extensions == ["sphinx.ext.autodoc", "sphinx_versioned.sphinx_"]
    assert extensions == ["sphinx.ext.autodoc"]
    configured = ConfigInject({"extensions": injected.extensions})
    assert configured.extensions.count("sphinx_versioned.sphinx_") == 1


def test_repeated_builds_restore_state(project: Project) -> None:
    repo, options = project
    repo.git.checkout("release")
    original = (
        vars(application)["Config"],
        config.Config,
        getattr(application.Sphinx, "add_stylesheet", None),
    )

    with pytest.raises(SystemExit):
        VersionedDocs(
            {
                **options,
                "select_branches": ["main"],
                "floating_badge": True,
                "sphinx_compatibility": True,
            }
        )

    def check_restored() -> None:
        assert repo.active_branch.name == "release"
        assert (
            vars(application)["Config"],
            config.Config,
            getattr(application.Sphinx, "add_stylesheet", None),
        ) == original
        assert not hasattr(ConfigInject, "versioned_handlers")

    check_restored()
    page = Path(options["output_dir"]) / "release" / "index.html"

    VersionedDocs({**options, "floating_badge": True})

    assert "rst-badge" in page.read_text()
    check_restored()

    VersionedDocs(options)

    assert "rst-badge" not in page.read_text()
    assert "rst-versions" in page.read_text()
    check_restored()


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
