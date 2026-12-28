import os
import shutil
from pathlib import Path


def main(path: str | Path) -> bool:
    """
    Method to cleanup `.git` and `docs` directory for setting up testing infrastructure.

    path : `str`
        CWD.
    """
    path = Path(path)

    if (path / ".git").exists():
        shutil.rmtree(path / ".git")
        print(f"rmdir: {path / '.git'}")

    if (path / "docs").exists():
        shutil.rmtree(path / "docs")
        print(f"rmdir: {path / 'docs'}")

    return True


if __name__ == "__main__":
    main(os.getcwd())
