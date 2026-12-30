# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "scipy", "numba", "pypardiso", "pillow"]
# ///
"""Tests how tools/cloth_measure.py reads the fabrics of the engine, with small tables made here.

Run it with: uv run tools/test_cloth_measure.py [NAME OF A TEST ...]
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent
MEASURED = """priv const MEASURED: [Measured; 3] = [
    Measured {},
    Measured { weight: 0.1, slides: 1.0, grips: 1.7320508 },
    Measured { weight: 0.2, slides: 0.5773503, grips: 1.0 },
]
"""


class Fabrics(unittest.TestCase):
    def slide(self, names):
        """Runs the tool in a folder of its own, where pkg/scene/fabrics.blood has the text `names`."""
        with tempfile.TemporaryDirectory() as folder:
            tools, scene = pathlib.Path(folder) / "tools", pathlib.Path(folder) / "pkg/scene"
            tools.mkdir()
            scene.mkdir(parents=True)
            for f in ("cloth_measure.py", "cloth_reference.py", "people_labels.py", "licenses.py"):
                shutil.copy(TOOLS / f, tools)
            (scene / "fabrics.blood").write_text(names)
            (scene / "measured.blood").write_text(MEASURED)
            return subprocess.run([sys.executable, tools / "cloth_measure.py", "slide"], capture_output=True, text=True)

    def test_each_fabric_has_the_numbers_of_its_row(self):
        r = self.slide('pub const FABRICS: [str; 3] = ["", "silk", "wool"]')
        self.assertEqual(r.stdout.splitlines(), ["silk: 45.0 degrees on polished metal, 60.0 on the same cloth", "wool: 30.0 degrees on polished metal, 45.0 on the same cloth"], r.stderr)

    def test_the_names_have_to_be_there(self):
        for names in ('pub const OTHERS: [str; 1] = ["wool"]', 'pub const FABRICS: [str; 1] = [""]'):
            r = self.slide(names)
            self.assertIn("fabrics.blood has no names of fabrics", r.stderr)
            self.assertEqual((r.stdout, r.returncode), ("", 1))


if __name__ == "__main__":
    unittest.main()
