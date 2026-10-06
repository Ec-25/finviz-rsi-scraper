"""Select and update the finvizfinance package used by the application."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE_NAME = "finvizfinance"
APP_DATA_NAME = "FinvizRsiScraper"
_PACKAGE_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.!+_-]*$")


def add_package_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the mutually exclusive package selection options to a parser."""
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--last-package",
        action="store_true",
        help="Install and use the latest finvizfinance release.",
    )
    group.add_argument(
        "--package-ver",
        metavar="VERSION",
        help="Install and use a specific finvizfinance release.",
    )
    group.add_argument(
        "--package-path",
        metavar="PATH",
        help="Use finvizfinance from an existing package directory.",
    )


def configure_package(
    *,
    install_latest: bool = False,
    package_version: str | None = None,
    package_path: str | None = None,
) -> Path | None:
    """Install or select a package directory and put it first on sys.path."""
    selected_path: Path | None = None

    if install_latest:
        selected_path = _install_package("latest")
    elif package_version is not None:
        selected_path = _install_package(package_version)
    elif package_path is not None:
        selected_path = _validate_package_path(Path(package_path).expanduser())
    else:
        selected_path = _read_active_package()

    if selected_path is not None:
        path_string = str(selected_path)
        if path_string in sys.path:
            sys.path.remove(path_string)
        sys.path.insert(0, path_string)

    return selected_path


def _app_data_root() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / APP_DATA_NAME
    return Path.home() / ".local" / "share" / APP_DATA_NAME


def _validate_package_path(package_path: Path) -> Path:
    resolved_path = package_path.resolve()
    if not resolved_path.is_dir():
        raise FileNotFoundError(f"Package directory does not exist: {resolved_path}")

    if resolved_path.name == PACKAGE_NAME and (resolved_path / "__init__.py").is_file():
        resolved_path = resolved_path.parent

    package_directory = resolved_path / PACKAGE_NAME
    module_file = resolved_path / f"{PACKAGE_NAME}.py"
    if not package_directory.is_dir() and not module_file.is_file():
        raise ValueError(
            f"Directory does not contain an importable {PACKAGE_NAME} package: "
            f"{resolved_path}"
        )
    return resolved_path


def _read_active_package() -> Path | None:
    packages_directory = _app_data_root() / "packages"
    active_file = packages_directory / "active-package.txt"
    if not active_file.exists():
        return None

    package_directory_name = active_file.read_text(encoding="utf-8").strip()
    if (
        not package_directory_name
        or Path(package_directory_name).name != package_directory_name
    ):
        raise ValueError(f"Invalid active package record: {active_file}")

    return _validate_package_path(packages_directory / package_directory_name)


def _pip_command() -> list[str]:
    if not getattr(sys, "frozen", False):
        return [sys.executable, "-m", "pip"]

    for executable_name in ("py", "python"):
        executable = shutil.which(executable_name)
        if executable:
            return [executable, "-m", "pip"]

    raise RuntimeError(
        "Updating finvizfinance from the packaged application requires Python "
        "and pip to be available on PATH."
    )


def _install_package(version: str) -> Path:
    if version != "latest" and not _PACKAGE_VERSION_PATTERN.fullmatch(version):
        raise ValueError(f"Invalid finvizfinance version: {version!r}")

    packages_directory = _app_data_root() / "packages"
    packages_directory.mkdir(parents=True, exist_ok=True)
    destination = packages_directory / version
    package_specifier = (
        PACKAGE_NAME if version == "latest" else f"{PACKAGE_NAME}=={version}"
    )

    with tempfile.TemporaryDirectory(
        prefix=".finvizfinance-", dir=packages_directory
    ) as temporary_directory:
        staged_path = Path(temporary_directory) / "package"
        subprocess.run(
            [
                *_pip_command(),
                "install",
                "--disable-pip-version-check",
                "--no-input",
                "--target",
                str(staged_path),
                package_specifier,
            ],
            check=True,
        )
        _validate_package_path(staged_path)
        _activate_staged_package(staged_path, destination, packages_directory, version)

    return destination


def _activate_staged_package(
    staged_path: Path,
    destination: Path,
    packages_directory: Path,
    version: str,
) -> None:
    backup_path: Path | None = None
    if destination.exists():
        backup_path = packages_directory / f".{version}-backup"
        if backup_path.exists():
            shutil.rmtree(backup_path)
        destination.replace(backup_path)

    try:
        staged_path.replace(destination)
        active_file = packages_directory / "active-package.txt"
        temporary_active_file = packages_directory / ".active-package.tmp"
        temporary_active_file.write_text(version, encoding="utf-8")
        temporary_active_file.replace(active_file)
    except OSError:
        if destination.exists():
            shutil.rmtree(destination)
        if backup_path is not None and backup_path.exists():
            backup_path.replace(destination)
        raise

    if backup_path is not None and backup_path.exists():
        shutil.rmtree(backup_path)
