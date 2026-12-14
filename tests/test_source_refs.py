"""Regression checks for line-aware source references and the offline example."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/codebase-onboarding/skills/codebase-onboarding/scripts"
spec = importlib.util.spec_from_file_location("scan", SCRIPTS / "scan.py")
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

SAM = """Transform: AWS::Serverless-2016-10-31
Resources:
  GetCart:
    Type: AWS::Serverless::Function
    Properties:
      Events:
        GetCart:
          Type: Api
          Properties:
            Method: GET
            Path: /cart
"""


class SourceRefsTests(unittest.TestCase):
    @unittest.skipUnless(scan.HAVE_YAML, "requires optional PyYAML")
    def test_sam_route_points_to_event_key_not_resource_with_same_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "template.yml").write_text(SAM, encoding="utf-8")
            atlas, _ = scan.build(tmp)
        route = next(edge for edge in atlas["edges"] if edge["kind"] == "routes")
        self.assertEqual(route["source"], ["template.yml:7"])
        self.assertEqual(atlas["apis"][0]["source"], "template.yml:7")

    def test_missing_location_uses_path_only(self):
        locate = scan.yaml_location_lookup(SAM, "template.yml")
        self.assertEqual(locate("Resources", "Unknown"), "template.yml")

    def test_checked_in_atlas_matches_offline_renderer(self):
        sample = ROOT / "docs/sample-atlas.json"
        atlas = json.loads(sample.read_text(encoding="utf-8"))
        self.assertNotIn("root", atlas["meta"])
        self.assertEqual(len(atlas["meta"]["revision"]), 40)
        self.assertTrue(all(edge["source"] for edge in atlas["edges"]))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "atlas.html")
            subprocess.run([sys.executable, str(SCRIPTS / "render.py"), str(sample),
                            "--out", str(out)], check=True, capture_output=True)
            self.assertIn("<title>AWS SAM Shopping Cart · Codebase Waypoints</title>", out.read_text(encoding="utf-8"))
            self.assertEqual(out.read_bytes(), (ROOT / "docs/sample-atlas.html").read_bytes())


if __name__ == "__main__":
    unittest.main()
