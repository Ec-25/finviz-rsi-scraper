import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from finviz_package import configure_package


class FinvizPackageTests(unittest.TestCase):
    def test_latest_install_is_saved_and_used_by_default(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"LOCALAPPDATA": temporary_directory}):
                def install_to_target(command, check):
                    self.assertTrue(check)
                    target = Path(command[command.index("--target") + 1])
                    package_directory = target / "finvizfinance"
                    package_directory.mkdir(parents=True)
                    (package_directory / "__init__.py").write_text("", encoding="utf-8")

                with patch("finviz_package.subprocess.run", side_effect=install_to_target) as run:
                    with patch.object(sys, "path", []):
                        installed_path = configure_package(install_latest=True)
                        default_path = configure_package()
                        self.assertEqual(sys.path[0], str(installed_path))

                self.assertEqual(installed_path, default_path)
                self.assertTrue((installed_path / "finvizfinance" / "__init__.py").is_file())
                self.assertEqual(run.call_args.args[0][-1], "finvizfinance")
                active_file = (
                    Path(temporary_directory)
                    / "FinvizRsiScraper"
                    / "packages"
                    / "active-package.txt"
                )
                self.assertEqual(active_file.read_text(encoding="utf-8"), "latest")

    def test_package_path_is_added_without_installing(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            package_directory = Path(temporary_directory) / "finvizfinance"
            package_directory.mkdir()
            (package_directory / "__init__.py").write_text("", encoding="utf-8")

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
                    package_directory = target / "finvizfinance"
                    package_directory.mkdir(parents=True)
                    (package_directory / "__init__.py").write_text("", encoding="utf-8")

                with patch("finviz_package.subprocess.run", side_effect=install_to_target) as run:
                    with patch.object(sys, "path", []):
                        selected_path = configure_package(package_version="1.5.0")

                self.assertEqual(run.call_args.args[0][-1], "finvizfinance==1.5.0")
                self.assertEqual(selected_path.name, "1.5.0")

    def test_invalid_version_is_rejected_before_installing(self):
        with patch("finviz_package.subprocess.run") as run:
            with self.assertRaises(ValueError):
                configure_package(package_version="../latest")
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
