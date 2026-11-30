import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-generate" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def _load_previz_module():
    """Load the plugin copy explicitly; the legacy root scripts may already be imported."""
    saved = {}
    for name in ("h3_generate", "h3_plan", "h3_paths", "h3_anchor"):
        if name in sys.modules:
            saved[name] = sys.modules.pop(name)
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location("h3_generate_previz", SCRIPTS / "h3_generate.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["h3_generate_previz"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        for name, loaded in saved.items():
            sys.modules[name] = loaded
        try:
            sys.path.remove(str(SCRIPTS))
        except ValueError:
            pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(directory: Path, *, shots=1, tamper=False):
    proxy = directory / "proxy.mp4"
    master = directory / "master.mp4"
    proxy.write_bytes(b"proxy")
    master.write_bytes(b"master")
    entry = {
        "shot_id": "s01",
        "spec": {"shot_size": "medium", "angle": "front", "movement": "static", "lens_mm": 35},
        "camera": {"rig_id": "medium_front_static", "lens_mm": 35},
        "outputs": {
            "master": {"path": str(master), "sha256": _sha(master)},
            "proxy": {"path": str(proxy), "sha256": _sha(proxy)},
        },
    }
    shots_data = [entry] if shots == 1 else [
        {**entry, "shot_id": "s01"},
        {**entry, "shot_id": "s02", "outputs": {"proxy": {"path": str(proxy), "sha256": _sha(proxy)}}},
    ]
    if tamper:
        entry["outputs"]["proxy"]["sha256"] = "0" * 64
        entry["outputs"]["master"]["sha256"] = "0" * 64
    path = directory / "previz_manifest.json"
    path.write_text(json.dumps({"schema_version": 1, "shots": shots_data}), encoding="utf-8")
    return path, proxy


class PrevizReferenceTests(unittest.TestCase):
    def test_single_shot_prefers_proxy(self):
        resolve_previz_reference = _load_previz_module().resolve_previz_reference

        with tempfile.TemporaryDirectory() as directory:
            path, proxy = _manifest(Path(directory))
            result = resolve_previz_reference(str(path))
            self.assertEqual(Path(result["path"]), proxy.resolve())
            self.assertEqual(result["shot_id"], "s01")

    def test_multi_shot_requires_shot_id(self):
        resolve_previz_reference = _load_previz_module().resolve_previz_reference

        with tempfile.TemporaryDirectory() as directory:
            path, _ = _manifest(Path(directory), shots=2)
            with self.assertRaises(RuntimeError):
                resolve_previz_reference(str(path))
            result = resolve_previz_reference(str(path), "s02")
            self.assertEqual(result["shot_id"], "s02")

    def test_unknown_shot_raises(self):
        resolve_previz_reference = _load_previz_module().resolve_previz_reference

        with tempfile.TemporaryDirectory() as directory:
            path, _ = _manifest(Path(directory), shots=2)
            with self.assertRaises(RuntimeError):
                resolve_previz_reference(str(path), "nope")

    def test_proxy_spec_issues_accepts_standard_proxy(self):
        module = _load_previz_module()
        probe = {
            "streams": [
                {
                    "codec_type": "video",
                    "width": 864,
                    "height": 480,
                    "avg_frame_rate": "12/1",
                    "sample_aspect_ratio": "1:1",
                }
            ]
        }
        self.assertEqual(module.proxy_spec_issues(probe), [])

    def test_proxy_spec_issues_flags_wrong_spec(self):
        module = _load_previz_module()
        probe = {
            "streams": [
                {
                    "codec_type": "video",
                    "width": 1344,
                    "height": 768,
                    "avg_frame_rate": "24/1",
                    "sample_aspect_ratio": "1:1",
                },
                {"codec_type": "audio"},
            ]
        }
        issues = module.proxy_spec_issues(probe)
        self.assertTrue(any("size" in issue for issue in issues))
        self.assertTrue(any("fps" in issue for issue in issues))
        self.assertTrue(any("audio" in issue for issue in issues))

    def test_sha_mismatch_raises(self):
        resolve_previz_reference = _load_previz_module().resolve_previz_reference

        with tempfile.TemporaryDirectory() as directory:
            path, _ = _manifest(Path(directory), tamper=True)
            with self.assertRaises(RuntimeError):
                resolve_previz_reference(str(path))


if __name__ == "__main__":
    unittest.main()
