import sys
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


class RefVideoOutputResolutionTests(unittest.TestCase):
    def test_loadvideo_input_previews_are_not_outputs(self):
        """ComfyUI lists LoadVideo previews as type=input; they are not renders."""
        from h3_generate import resolve_output_paths

        record = {
            "outputs": {
                "204": {
                    "images": [
                        {
                            "filename": "h3lite_proxy.mp4",
                            "subfolder": "",
                            "type": "input",
                        }
                    ],
                    "animated": [True],
                },
                "15": {
                    "images": [
                        {
                            "filename": "render.mp4",
                            "subfolder": "",
                            "type": "output",
                        }
                    ],
                    "animated": [True],
                },
            }
        }
        paths = resolve_output_paths(record, Path("E:/ComfyUI/output"))
        self.assertEqual([path.name for path in paths], ["render.mp4"])

    def test_output_entries_without_type_still_resolve(self):
        from h3_generate import resolve_output_paths

        record = {"outputs": {"15": {"images": [{"filename": "render.mp4"}]}}}
        paths = resolve_output_paths(record, Path("E:/ComfyUI/output"))
        self.assertEqual([path.name for path in paths], ["render.mp4"])


if __name__ == "__main__":
    unittest.main()
