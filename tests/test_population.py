import json
import tempfile
import unittest
from pathlib import Path
from statistics import mean

from phipopulation.population import encode_snapshot, generate, import_snapshot, save, digest, canonical
from phipopulation.scenario import load

SCENE = load(Path("examples/commons.json"))

class Population(unittest.TestCase):
    def test_identity(self):
        for size in (9,27,108,369,1000):
            state = generate({**SCENE,"size":size})
            self.assertEqual(len({e["id"] for e in state["entities"]}),size)
            self.assertEqual({e["opt_in"] for e in state["entities"]},{False})
        self.assertEqual(encode_snapshot(SCENE), encode_snapshot(SCENE))
        self.assertNotEqual(encode_snapshot(SCENE),encode_snapshot({**SCENE,"seed":370}))
        self.assertEqual(generate(SCENE)["entities"][0],generate({**SCENE,"size":30})["entities"][0])

    def test_distribution(self):
        for seed in (1, 27, 369):
            rows = generate({**SCENE,"seed":seed,"size":1000})["entities"]
            self.assertTrue(455 < mean(e["preferences"]["solitude"] for e in rows) < 545)
            low = [e["preferences"]["cooperation"] for e in rows if e["preferences"]["exploration"] < 250]
            high = [e["preferences"]["cooperation"] for e in rows if e["preferences"]["exploration"] >= 750]
            self.assertGreater(mean(high)-mean(low),300)
            for policy in ("solitude","commons","explore"):
                self.assertTrue(265 <= sum(e["policy"] == policy for e in rows) <= 400)

    def test_roundtrip_migration_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "state.json")
            save(path,SCENE)
            self.assertEqual(path.read_bytes(),encode_snapshot(SCENE))
            with self.assertRaises(FileExistsError):
                save(path,SCENE)
            doc = import_snapshot(path.read_bytes())
            for corrupt in ("future_schema","tampered_genesis","bad_hash"):
                bad = json.loads(path.read_bytes())
                if corrupt == "future_schema":
                    bad["schema"] = "phipopulation.snapshot.v2"
                elif corrupt == "tampered_genesis":
                    bad["state"]["entities"][0]["resources"] += 1
                    bad["sha256"] = digest(bad["state"])
                else:
                    bad["sha256"] = "0"*64
                with self.subTest(corrupt=corrupt), self.assertRaises(ValueError):
                    import_snapshot(canonical(bad))
            self.assertEqual(doc["sha256"],digest(doc["state"]))
