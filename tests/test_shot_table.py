import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-director" / "scripts"
sys.path.insert(0, str(SCRIPTS))

TABLE = """\
| # | 秒 | 景别 | 摄影机 | 动作（含完成态） | 台词/声音 | 首帧 | 尾帧 | 路线 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3.0 | WIDE | 缓推 | 她停步 | 雨声 | K1 | K2 | FL2VA |
| 2 | 2.0 | CU | 过肩右 / 固定 / 50mm | 他回头 | 无 | K2 | K3 | Ref2VA |
| 3 | 2.5 | MEDIUM | 环绕 / 35mm | 两人交换位置 | 脚步 | K3 | K4 | FL2VA |
"""


class ShotTableTests(unittest.TestCase):
    def test_table_to_spec(self):
        import shot_table

        spec, warnings = shot_table.convert_table(
            TABLE, target_object="Opponent", foreground_object="Hero", scene_id="test"
        )
        self.assertEqual(warnings, [])
        shots = spec["shots"]
        self.assertEqual([shot["shot_size"] for shot in shots], ["wide", "close", "medium"])
        self.assertEqual([shot["movement"] for shot in shots], ["push_in", "static", "orbit"])
        self.assertEqual(shots[1]["angle"], "over_shoulder_r")
        self.assertEqual(shots[1]["lens_mm"], 50.0)
        self.assertEqual(shots[0]["duration_s"], 3.0)
        self.assertEqual(shots[1]["foreground_object"], "Hero")
        self.assertEqual(spec["defaults"]["target_object"], "Opponent")

    def test_ots_without_foreground_warns(self):
        import shot_table

        _, warnings = shot_table.convert_table(TABLE, target_object="Hero")
        self.assertTrue(any("over-shoulder" in warning for warning in warnings))

    def test_table_requires_target(self):
        import shot_table

        with self.assertRaises(ValueError):
            shot_table.convert_table(TABLE)

    def test_unknown_size_falls_back_with_warning(self):
        import shot_table

        table = TABLE.replace("WIDE", "GIGANTIC")
        spec, warnings = shot_table.convert_table(table, target_object="Hero")
        self.assertEqual(spec["shots"][0]["shot_size"], "medium")
        self.assertTrue(any("unknown 景别" in warning for warning in warnings))

    def test_spec_to_table_round_trip(self):
        import json

        import shot_table

        spec, _ = shot_table.convert_table(TABLE, target_object="Hero", scene_id="test")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shots.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            table = shot_table.spec_to_table(path)
        self.assertIn("| # | 秒 | 景别 | 摄影机 |", table)
        self.assertIn("WIDE", table)
        self.assertIn("CU", table)
        self.assertIn("过肩右 / 固定 / 50mm", table)
        self.assertIn("缓推", table)


if __name__ == "__main__":
    unittest.main()
