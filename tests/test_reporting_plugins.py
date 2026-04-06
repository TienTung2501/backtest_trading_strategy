import tempfile
import textwrap
import unittest
from pathlib import Path

from quantsystem.reporting import ReportRegistry


class ReportingPluginTests(unittest.TestCase):
    def test_load_external_plugin_directory(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            plugin_file = Path(tmp_dir) / "custom_plugin.py"
            plugin_file.write_text(
                textwrap.dedent(
                    """
                    from quantsystem.reporting.base import ReportContext
                    from quantsystem.reporting.base import BaseReport
                    from quantsystem.reporting import ReportRegistry

                    class CustomHealthReport(BaseReport):
                        report_name = "custom_health"

                        def generate(self, context: ReportContext):
                            return {"health": {"ok": True, "mode": context.mode}}

                    ReportRegistry.register(
                        "custom_health",
                        CustomHealthReport,
                        aliases=["health_report"],
                        source="plugin",
                    )
                    """
                ),
                encoding="utf-8",
            )

            report_name = "custom_health"
            self.assertNotIn(report_name, ReportRegistry.names())

            out = ReportRegistry.load_plugin_dirs([tmp_dir], fail_on_error=True)
            self.assertEqual(len(out["errors"]), 0)
            self.assertIn(report_name, ReportRegistry.names())

            instance = ReportRegistry.create("health_report")
            self.assertEqual(instance.report_name, report_name)


if __name__ == "__main__":
    unittest.main()
