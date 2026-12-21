import json
from pathlib import Path
import unittest

from phipopulation.experiments import experiment, paired, check
from phipopulation.scenario import load

class Uncertainty(unittest.TestCase):
    def test_known_effect_and_null(self):
        x={1:0,2:1,3:2,4:4}
        self.assertEqual(paired(x,x)["interval"],[0,0])
        self.assertEqual(paired(x,{s:v+5 for s,v in x.items()})["interval"],[5,5])
        result=paired(x,{1:1,2:2,3:3},5)
        self.assertEqual((result["mean_delta"],result["paired_runs"],result["excluded_pairs"]),(1,3,2))
        self.assertIsNone(paired(x,{1:0})["interval"])

    def test_preregistered_comparison_repeats(self):
        plan=json.loads(Path("examples/preregistered.json").read_bytes())
        scene=load(Path("examples/commons.json"))
        first=experiment(scene,plan)
        self.assertEqual(first,experiment(scene,plan))
        self.assertEqual(first["planned"],45)
        self.assertEqual(first["paired"]["gifting"]["mean_delta"],0)
        self.assertGreater(first["paired"]["adverse-overhead"]["mean_delta"],0)
        with self.assertRaises(ValueError):
            check({**plan,"seeds":[1,2,2]})
