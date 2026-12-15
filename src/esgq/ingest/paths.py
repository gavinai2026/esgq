"""Path display helpers shared by readers."""

from pathlib import Path


def display_path(path: Path) -> str:
    """Prefer a path relative to the working directory."""

    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()
