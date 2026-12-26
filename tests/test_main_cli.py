import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from main import run_cli


class MainCliTests(unittest.TestCase):
    def test_configuration_error_is_printed_before_exit_pause(self):
        output = StringIO()
        with patch("sys.argv", ["main.py"]):
            with patch(
                "main.configure_package",
                side_effect=RuntimeError("missing dependency: numpy"),
            ):
                with patch("builtins.input") as pause:
                    with redirect_stdout(output):
                        exit_code = run_cli()

        self.assertEqual(exit_code, 1)
        self.assertIn("missing dependency: numpy", output.getvalue())
        pause.assert_called_once_with("Press Enter to exit...")


if __name__ == "__main__":
    unittest.main()
