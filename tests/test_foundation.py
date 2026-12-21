import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from phipopulation.scenario import load, validate


class Foundation(unittest.TestCase):
    def test_valid_cli(self):
        result = subprocess.check_output([sys.executable, "-m", "phipopulation", "validate", "examples/commons.json"])
        output = json.loads(result)
        self.assertEqual((output["classification"], output["authority"], output["scenario"]["size"]), ("DESIGN", "none", 27))

    def test_default_refusal(self):
        item = load(Path("examples/commons.json"))
        for patch in ({"authority":"live"},{"unknown":1},{"seed":True},{"size":10001},{"classification":"LIVE"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate({**item, **patch})
        self.assertNotEqual(subprocess.run([sys.executable, "-m", "phipopulation", "dispatch"], capture_output=True).returncode, 0)

    def test_wire_rejections(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "bad.json")
            for raw in (b'{"x":1,"x":2}', b" "*4097, b"["*1800+b"]"*1800):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    load(path)


if __name__ == "__main__":
    unittest.main()
