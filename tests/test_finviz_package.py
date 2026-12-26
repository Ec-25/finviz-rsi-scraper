import json
import os
import sys
import sysconfig
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from finviz_package import (
    _activate_staged_package,
    _pip_command,
    _verify_package_import,
    configure_package,
)


def create_package(target: Path, version: str = "1.7.1") -> None:
    package_directory = target / "finvizfinance"
    package_directory.mkdir(parents=True)
    (package_directory / "__init__.py").write_text("", encoding="utf-8")
    (package_directory / "quote.py").write_text("", encoding="utf-8")
    metadata_directory = target / f"finvizfinance-{version}.dist-info"
    metadata_directory.mkdir()
    (metadata_directory / "METADATA").write_text(
        f"Name: finvizfinance\nVersion: {version}\n", encoding="utf-8"
    )


class FinvizPackageTests(unittest.TestCase):
    def test_latest_install_is_saved_and_used_by_default(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                def install_to_target(command, check):
                    self.assertTrue(check)
                    target = Path(command[command.index("--target") + 1])
                    create_package(target)

                with patch(
                    "finviz_package._pip_command", return_value=["python", "-m", "pip"]
                ):
                    with patch(
                        "finviz_package.subprocess.run", side_effect=install_to_target
                    ) as run:
                        with patch.object(sys, "frozen", True, create=True):
                            with patch(
                                "finviz_package._fetch_latest_package_version",
                                return_value="1.7.1",
                            ):
                                with patch.object(sys, "path", []):
                                    installed_path = configure_package(
                                        install_latest=True
                                    )
                                    default_path = configure_package()
                                    self.assertEqual(
                                        sys.path[0], str(installed_path)
                                    )

                self.assertEqual(installed_path, default_path)
                self.assertTrue(
                    (installed_path / "finvizfinance" / "__init__.py").is_file()
                )
                self.assertEqual(run.call_args.args[0][-1], "finvizfinance")
                active_file = (
                    Path(temporary_directory)
                    / "FinvizRsiScraper"
                    / "packages-v2"
                    / "active-package.txt"
                )
                self.assertEqual(active_file.read_text(encoding="utf-8"), "latest")
                self.assertEqual(run.call_count, 1)

    def test_frozen_first_run_installs_latest_without_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                def install_to_target(command, check):
                    self.assertTrue(check)
                    self.assertIn("--no-deps", command)
                    create_package(Path(command[command.index("--target") + 1]))

                with patch.object(sys, "frozen", True, create=True):
                    with patch(
                        "finviz_package._pip_command",
                        return_value=["python", "-m", "pip"],
                    ):
                        with patch(
                            "finviz_package.subprocess.run",
                            side_effect=install_to_target,
                        ) as run:
                            with patch.object(sys, "path", []):
                                selected_path = configure_package()

                self.assertEqual(selected_path.name, "latest")
                self.assertEqual(run.call_count, 1)

    def test_broken_cached_package_does_not_trigger_repeated_downloads(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                packages_directory = (
                    Path(temporary_directory)
                    / "FinvizRsiScraper"
                    / "packages-v2"
                )
                broken_path = packages_directory / "latest"
                create_package(broken_path)
                (broken_path / "finvizfinance" / "quote.py").write_text(
                    "import numpy", encoding="utf-8"
                )
                (packages_directory / "active-package.txt").write_text(
                    "latest", encoding="utf-8"
                )

                with patch.object(sys, "frozen", True, create=True):
                    with patch(
                        "finviz_package._fetch_latest_package_version",
                        return_value="1.7.1",
                    ):
                        with patch.object(sys, "path", []):
                            with patch("finviz_package.subprocess.run") as run:
                                with self.assertRaisesRegex(
                                    RuntimeError, "bundled baseline"
                                ):
                                    configure_package()

                run.assert_not_called()

    def test_locked_old_package_backup_does_not_fail_activation(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            packages_directory = root / "FinvizRsiScraper" / "packages-v2"
            packages_directory.mkdir(parents=True)
            destination = packages_directory / "latest"
            staged_path = root / "staged"
            create_package(destination)
            create_package(staged_path)

            with self.assertWarnsRegex(RuntimeWarning, "Package activated"):
                with patch(
                    "finviz_package.shutil.rmtree",
                    side_effect=PermissionError("file is locked"),
                ):
                    _activate_staged_package(
                        staged_path,
                        destination,
                        packages_directory,
                        "latest",
                    )

            self.assertTrue((destination / "finvizfinance" / "quote.py").is_file())
            active_file = packages_directory / "active-package.txt"
            self.assertEqual(active_file.read_text(encoding="utf-8"), "latest")
            self.assertEqual(len(list(packages_directory.glob(".latest-backup-*"))), 1)

            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                with patch.object(sys, "frozen", True, create=True):
                    with patch(
                        "finviz_package._fetch_latest_package_version",
                        return_value="1.7.1",
                    ):
                        with patch.object(sys, "path", []):
                            selected_path = configure_package()

            self.assertEqual(selected_path, destination)
            self.assertEqual(len(list(packages_directory.glob(".latest-backup-*"))), 0)

    def test_new_release_updates_only_finvizfinance(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                packages_directory = (
                    Path(temporary_directory)
                    / "FinvizRsiScraper"
                    / "packages-v2"
                )
                current_package = packages_directory / "latest"
                create_package(current_package, version="1.7.1")
                (packages_directory / "active-package.txt").write_text(
                    "latest", encoding="utf-8"
                )

                def install_to_target(command, check):
                    self.assertTrue(check)
                    self.assertIn("--no-deps", command)
                    self.assertEqual(command[-1], "finvizfinance==1.8.0")
                    create_package(
                        Path(command[command.index("--target") + 1]),
                        version="1.8.0",
                    )

                with patch.object(sys, "frozen", True, create=True):
                    with patch(
                        "finviz_package._fetch_latest_package_version",
                        return_value="1.8.0",
                    ):
                        with patch(
                            "finviz_package._pip_command",
                            return_value=["python", "-m", "pip"],
                        ):
                            with patch(
                                "finviz_package.subprocess.run",
                                side_effect=install_to_target,
                            ) as run:
                                with patch.object(sys, "path", []):
                                    selected_path = configure_package()

                self.assertEqual(selected_path, current_package)
                self.assertTrue(
                    (
                        selected_path
                        / "finvizfinance-1.8.0.dist-info"
                        / "METADATA"
                    ).is_file()
                )
                self.assertFalse((selected_path / "numpy").exists())
                self.assertEqual(run.call_count, 1)

    def test_release_requiring_unbundled_dependency_keeps_cached_version(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                packages_directory = (
                    Path(temporary_directory)
                    / "FinvizRsiScraper"
                    / "packages-v2"
                )
                current_package = packages_directory / "latest"
                create_package(current_package, version="1.7.1")
                (packages_directory / "active-package.txt").write_text(
                    "latest", encoding="utf-8"
                )

                def install_to_target(command, check):
                    self.assertTrue(check)
                    new_package = Path(command[command.index("--target") + 1])
                    create_package(new_package, version="1.8.0")
                    (new_package / "finvizfinance" / "quote.py").write_text(
                        "import unbundled_dependency", encoding="utf-8"
                    )

                with patch.object(sys, "frozen", True, create=True):
                    with patch(
                        "finviz_package._fetch_latest_package_version",
                        return_value="1.8.0",
                    ):
                        with patch(
                            "finviz_package._pip_command",
                            return_value=["python", "-m", "pip"],
                        ):
                            with patch(
                                "finviz_package.subprocess.run",
                                side_effect=install_to_target,
                            ) as run:
                                with patch.object(sys, "path", []):
                                    with self.assertWarnsRegex(
                                        RuntimeWarning, "keeping cached version 1.7.1"
                                    ):
                                        selected_path = configure_package()

                self.assertEqual(selected_path, current_package)
                self.assertEqual(run.call_count, 1)
                self.assertTrue(
                    (
                        current_package
                        / "finvizfinance-1.7.1.dist-info"
                        / "METADATA"
                    ).is_file()
                )

    def test_package_path_is_added_without_installing(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            package_directory = Path(temporary_directory) / "finvizfinance"
            package_directory.mkdir()
            (package_directory / "__init__.py").write_text("", encoding="utf-8")
            (package_directory / "quote.py").write_text("", encoding="utf-8")

            with patch.object(sys, "path", []):
                selected_path = configure_package(package_path=str(package_directory))
                self.assertEqual(sys.path, [temporary_directory])

            self.assertEqual(selected_path, Path(temporary_directory).resolve())

    def test_specific_version_is_installed_and_activated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                def install_to_target(command, check):
                    self.assertTrue(check)
                    target = Path(command[command.index("--target") + 1])
                    create_package(target)

                with patch(
                    "finviz_package._pip_command",
                    return_value=["python", "-m", "pip"],
                ):
                    with patch(
                        "finviz_package.subprocess.run", side_effect=install_to_target
                    ) as run:
                        with patch.object(sys, "path", []):
                            selected_path = configure_package(package_version="1.5.0")

                self.assertEqual(run.call_args.args[0][-1], "finvizfinance==1.5.0")
                self.assertEqual(selected_path.name, "1.5.0")

    def test_pinned_cached_version_is_not_automatically_updated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                packages_directory = (
                    Path(temporary_directory)
                    / "FinvizRsiScraper"
                    / "packages-v2"
                )
                pinned_path = packages_directory / "1.5.0"
                create_package(pinned_path, version="1.5.0")
                (packages_directory / "active-package.txt").write_text(
                    "1.5.0", encoding="utf-8"
                )

                with patch.object(sys, "frozen", True, create=True):
                    with patch(
                        "finviz_package._fetch_latest_package_version"
                    ) as fetch_latest:
                        with patch.object(sys, "path", []):
                            selected_path = configure_package()

                self.assertEqual(selected_path, pinned_path)
                fetch_latest.assert_not_called()

    def test_invalid_version_is_rejected_before_installing(self):
        with patch("finviz_package.subprocess.run") as run:
            with self.assertRaises(ValueError):
                configure_package(package_version="../latest")
        run.assert_not_called()

    def test_missing_stdlib_module_reports_bundled_dependency_fix(self):
        for module_name in ("zoneinfo", "secrets", "concurrent"):
            with self.subTest(module_name=module_name):
                missing_module = ModuleNotFoundError(
                    f"No module named '{module_name}'", name=module_name
                )
                with patch(
                    "finviz_package.importlib.import_module",
                    side_effect=missing_module,
                ):
                    with self.assertRaisesRegex(
                        RuntimeError, "missing dependency modules"
                    ):
                        _verify_package_import()

    def test_frozen_pip_uses_a_python_matching_the_executable(self):
        expected_runtime = {
            "version": list(sys.version_info[:2]),
            "implementation": sys.implementation.name,
            "platform": sysconfig.get_platform(),
        }
        with patch.object(sys, "frozen", True, create=True):
            with patch(
                "finviz_package.shutil.which",
                side_effect=lambda name: "py.exe" if name == "py" else None,
            ):
                with patch(
                    "finviz_package.subprocess.run",
                    side_effect=[
                        SimpleNamespace(stdout=json.dumps(expected_runtime)),
                        SimpleNamespace(),
                    ],
                ) as run:
                    command = _pip_command()

        self.assertEqual(
            command,
            ["py.exe", f"-{sys.version_info.major}.{sys.version_info.minor}", "-m", "pip"],
        )
        self.assertIn("-c", run.call_args_list[0].args[0])


if __name__ == "__main__":
    unittest.main()
