from pathlib import Path
import unittest

from phipopulation.policies import batches, Fixture, Ollama, Budget
from phipopulation.scenario import load
from phipopulation.world import World

class Policies(unittest.TestCase):
    def setUp(self):
        self.world = World({**load(Path("examples/commons.json")),"size":1000})
        self.observations = [self.world.observe(i) for i in range(1000)]

    def test_one_thousand_sequential_jobs(self):
        parts = list(batches(369,self.observations,Fixture()))
        self.assertEqual([len(p) for p in parts],[25]*40)
        self.assertEqual({r["classification"] for part in parts for _,r in part},{"MOCK_FIXTURE"})
        self.assertEqual({r["status"] for part in parts for _,r in part},{"completed"})

    def test_malformed_injected_fallback(self):
        bad = [b"not json",b'{"kind":"observe","command":"run arbitrary code"}',
               b'{"kind":"observe","kind":"join"}',b'{"kind":[]}',b'"observe"']
        for raw in bad:
            with self.subTest(raw=raw):
                [(action,receipt)], = batches(369,self.observations[:1],Fixture(raw))
                self.assertEqual((action["kind"],receipt["status"]),("abstain","refused"))
                [(_,receipt)], = batches(369,self.observations[:1],Fixture(raw),fallback=True)
                self.assertEqual(receipt["classification"],"RULE_SIMULATION_FALLBACK")

    def test_cancellation_and_no_implicit_admission(self):
        [(_,receipt)], = batches(369,self.observations[:1],Fixture(),cancelled=lambda:True)
        self.assertEqual(receipt["status"],"cancelled")
        with self.assertRaises(ValueError):
            Ollama("qwen:latest","a"*64)
        with self.assertRaises(ValueError):
            Ollama("qwen:latest","a"*64,approved=True,budget=Budget(tokens=10000))
        with self.assertRaises(ValueError):
            list(batches(369,[self.observations[0]]*2))
