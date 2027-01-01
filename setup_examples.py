"""Install fictional inputs once without replacing existing work."""

from pathlib import Path
from shutil import copytree


def install(root: Path) -> None:
    folders = ("content", "profiles")
    for folder in (*folders, "filenames.toml"):
        target = root / folder
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"{folder} already exists. Keep your existing inputs.")
    with (root / "filenames.toml").open("xb") as output:
        output.write((root / "examples/filenames.toml").read_bytes())
    for folder in folders:
        copytree(root / "examples" / folder, root / folder)


if __name__ == "__main__":
    try:
        install(Path(__file__).resolve().parent)
    except FileExistsError as error:
        raise SystemExit(str(error)) from None
