"""Select and update the finvizfinance package used by the application."""

import argparse
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import warnings
from uuid import uuid4
from pathlib import Path
from urllib.request import Request, urlopen

PACKAGE_NAME = "finvizfinance"
APP_DATA_NAME = "FinvizRsiScraper"
PACKAGE_CACHE_NAME = "packages-v2"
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
    packages_directory = _package_cache_directory()
    if getattr(sys, "frozen", False):
        _cleanup_stale_package_backups(packages_directory)

    selected_path: Path | None = None

    if install_latest:
        selected_path = _install_package("latest")
    elif package_version is not None:
        _validate_package_version(package_version)
        destination = packages_directory / package_version
        if destination.is_dir():
            try:
                selected_path = _validate_package_path(destination)
            except (FileNotFoundError, ValueError):
                selected_path = _install_package(package_version)
            else:
                _write_active_package(destination.parent, package_version)
        else:
            selected_path = _install_package(package_version)
    elif package_path is not None:
        selected_path = _validate_package_path(Path(package_path).expanduser())
    else:
        selected_path = _read_active_package(packages_directory)
        if selected_path is None and getattr(sys, "frozen", False):
            selected_path = _install_package("latest")
        elif (
            selected_path is not None
            and selected_path.name == "latest"
            and getattr(sys, "frozen", False)
        ):
            selected_path = _update_package_if_available(selected_path)

    if selected_path is not None:
        _add_package_to_path(selected_path)

    _verify_package_import()

    return selected_path


def _add_package_to_path(package_path: Path) -> None:
    path_string = str(package_path)
    if path_string in sys.path:
        sys.path.remove(path_string)
    sys.path.insert(0, path_string)


def _clear_package_modules() -> None:
    for module_name in tuple(sys.modules):
        if module_name == PACKAGE_NAME or module_name.startswith(f"{PACKAGE_NAME}."):
            del sys.modules[module_name]


def _verify_package_import() -> None:
    _clear_package_modules()
    try:
        importlib.import_module(f"{PACKAGE_NAME}.quote")
    except ModuleNotFoundError as error:
        missing_module = error.name.partition(".")[0] if error.name else ""
        if missing_module in sys.stdlib_module_names:
            raise RuntimeError(
                f"This executable is missing Python's standard-library module "
                f"'{missing_module}'. Rebuild the executable with the missing "
                "dependency modules included."
            ) from error
        raise RuntimeError(
            f"Unable to load {PACKAGE_NAME}.quote or one of its dependencies: {error}. "
            "The package may require a dependency that is not in the executable's "
            "bundled baseline."
        ) from error
    except (ImportError, OSError) as error:
        raise RuntimeError(
            f"Unable to load {PACKAGE_NAME}.quote or one of its dependencies: {error}. "
            "The package may require a dependency that is not in the executable's "
            "bundled baseline."
        ) from error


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


def _package_cache_directory() -> Path:
    return _app_data_root() / PACKAGE_CACHE_NAME


def _read_active_package(packages_directory: Path) -> Path | None:
    active_file = packages_directory / "active-package.txt"
    if not active_file.exists():
        return None

    package_directory_name = active_file.read_text(encoding="utf-8").strip()
    if (
        not package_directory_name
        or Path(package_directory_name).name != package_directory_name
    ):
        raise ValueError(f"Invalid active package record: {active_file}")

    try:
        return _validate_package_path(packages_directory / package_directory_name)
    except (FileNotFoundError, ValueError):
        return None


def _validate_package_version(version: str) -> None:
    if version != "latest" and not _PACKAGE_VERSION_PATTERN.fullmatch(version):
        raise ValueError(f"Invalid finvizfinance version: {version!r}")


def _read_installed_package_version(package_path: Path) -> str | None:
    for metadata_directory in package_path.iterdir():
        if (
            not metadata_directory.is_dir()
            or not metadata_directory.name.startswith(f"{PACKAGE_NAME}-")
            or not metadata_directory.name.endswith(".dist-info")
        ):
            continue

        metadata_file = metadata_directory / "METADATA"
        if not metadata_file.is_file():
            continue
        for line in metadata_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("Version:"):
                version = line.partition(":")[2].strip()
                _validate_package_version(version)
                return version
    return None


def _fetch_latest_package_version() -> str:
    request = Request(
        f"https://pypi.org/pypi/{PACKAGE_NAME}/json",
        headers={"User-Agent": "FinvizRsiScraper"},
    )
    with urlopen(request, timeout=5) as response:
        package_data = json.load(response)

    version = package_data["info"]["version"]
    if not isinstance(version, str):
        raise ValueError("PyPI returned an invalid package version.")
    _validate_package_version(version)
    return version


def _update_package_if_available(package_path: Path) -> Path:
    try:
        installed_version = _read_installed_package_version(package_path)
        if installed_version is None:
            raise ValueError("The cached package has no version metadata.")
        latest_version = _fetch_latest_package_version()
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        warnings.warn(
            f"Could not check for a {PACKAGE_NAME} update; using cached "
            f"version {package_path.name}: {error}",
            RuntimeWarning,
            stacklevel=2,
        )
        return package_path

    if latest_version == installed_version:
        return package_path

    try:
        return _install_package(latest_version, cache_name="latest")
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        warnings.warn(
            f"Could not apply {PACKAGE_NAME} {latest_version}; keeping cached "
            f"version {installed_version}: {error}",
            RuntimeWarning,
            stacklevel=2,
        )
        return package_path


def _matching_python_command() -> list[str]:
    major, minor = sys.version_info[:2]
    expected_runtime = {
        "version": [major, minor],
        "implementation": sys.implementation.name,
        "platform": sysconfig.get_platform(),
    }
    candidates: list[list[str]] = []
    launcher = shutil.which("py")
    if launcher:
        candidates.append([launcher, f"-{major}.{minor}"])
    python = shutil.which("python")
    if python:
        candidates.append([python])

    runtime_check = (
        "import json, sys, sysconfig; "
        "print(json.dumps({'version': list(sys.version_info[:2]), "
        "'implementation': sys.implementation.name, "
        "'platform': sysconfig.get_platform()}))"
    )
    for candidate in candidates:
        try:
            result = subprocess.run(
                [*candidate, "-c", runtime_check],
                check=True,
                capture_output=True,
                text=True,
            )
            if json.loads(result.stdout) != expected_runtime:
                continue
        except (OSError, subprocess.CalledProcessError, json.JSONDecodeError):
            continue
        return candidate

    raise RuntimeError(
        f"The packaged application requires Python {major}.{minor} "
        f"({sysconfig.get_platform()}) on PATH."
    )


def _pip_command() -> list[str]:
    if not getattr(sys, "frozen", False):
        return [sys.executable, "-m", "pip"]

    python_command = _matching_python_command()
    try:
        subprocess.run(
            [*python_command, "-m", "pip", "--version"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        major, minor = sys.version_info[:2]
        raise RuntimeError(
            f"Python {major}.{minor} matching this executable was found, but pip "
            f"is unavailable."
        ) from error
    return [*python_command, "-m", "pip"]


def _install_package(version: str, *, cache_name: str | None = None) -> Path:
    _validate_package_version(version)

    packages_directory = _package_cache_directory()
    packages_directory.mkdir(parents=True, exist_ok=True)
    cache_name = cache_name or version
    _validate_package_version(cache_name)
    destination = packages_directory / cache_name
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
                *(
                    ["--no-deps"]
                    if getattr(sys, "frozen", False)
                    else ["--ignore-installed"]
                ),
                "--target",
                str(staged_path),
                package_specifier,
            ],
            check=True,
        )
        _validate_package_path(staged_path)
        _verify_staged_package(staged_path)
        _activate_staged_package(
            staged_path, destination, packages_directory, cache_name
        )

    return destination


def _verify_staged_package(staged_path: Path) -> None:
    staged_path_string = str(staged_path)
    _add_package_to_path(staged_path)
    try:
        _verify_package_import()
    finally:
        _clear_package_modules()
        if staged_path_string in sys.path:
            sys.path.remove(staged_path_string)


def _activate_staged_package(
    staged_path: Path,
    destination: Path,
    packages_directory: Path,
    version: str,
) -> None:
    backup_path: Path | None = None
    if destination.exists():
        backup_path = packages_directory / f".{version}-backup-{uuid4().hex}"
        destination.replace(backup_path)

    try:
        staged_path.replace(destination)
        _write_active_package(packages_directory, version)
    except OSError:
        if destination.exists():
            shutil.rmtree(destination)
        if backup_path is not None and backup_path.exists():
            backup_path.replace(destination)
        raise

    if backup_path is not None and backup_path.exists():
        try:
            shutil.rmtree(backup_path)
        except OSError as error:
            warnings.warn(
                f"Package activated, but its previous backup could not be removed "
                f"({backup_path}): {error}",
                RuntimeWarning,
                stacklevel=2,
            )


def _write_active_package(packages_directory: Path, version: str) -> None:
    active_file = packages_directory / "active-package.txt"
    temporary_active_file = packages_directory / ".active-package.tmp"
    temporary_active_file.write_text(version, encoding="utf-8")
    temporary_active_file.replace(active_file)


def _cleanup_stale_package_backups(packages_directory: Path) -> None:
    if not packages_directory.is_dir():
        return

    for backup_path in packages_directory.iterdir():
        if not backup_path.name.startswith(".") or "-backup" not in backup_path.name:
            continue
        try:
            if backup_path.is_dir():
                shutil.rmtree(backup_path)
            else:
                backup_path.unlink()
        except OSError as error:
            warnings.warn(
                f"Could not remove old package backup {backup_path}: {error}",
                RuntimeWarning,
                stacklevel=2,
            )
