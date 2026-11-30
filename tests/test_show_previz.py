import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "qoder-plugin" / "skills" / "h3-generate" / "scripts"
VALIDATOR = SCRIPTS / "h3_show_validate.py"
SHOWRUNNER = SCRIPTS / "h3_showrunner.py"

# 1x1 transparent PNG; enough for path checks without an external fixture.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl6AAAAAASUVORK5CYII="
)


def _project(directory: Path, *, include_previz=True, include_manifest=True, conflict=False):
    (directory / "prompts").mkdir(parents=True, exist_ok=True)
    (directory / "refs").mkdir(parents=True, exist_ok=True)
    (directory / "prompts" / "s01.txt").write_text("A test shot with <Picture 1>.", encoding="utf-8")
    (directory / "refs" / "face.png").write_bytes(PNG)
    (directory / "refs" / "body.png").write_bytes(PNG)
    (directory / "white.png").write_bytes(PNG)
    proxy = directory / "proxy.mp4"
    proxy.write_bytes(b"fake proxy")
    (directory / "other.mp4").write_bytes(b"other proxy")
    manifest = {
        "schema_version": 1,
        "shots": [
            {
                "shot_id": "s01",
                "spec": {},
                "camera": {},
                "outputs": {"proxy": {"path": str(proxy)}},
            }
        ],
    }
    if include_manifest:
        (directory / "previz_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    shot = {
        "id": "s01",
        "prompt": "prompts/s01.txt",
        "mode": "ref2va",
        "template": "h3_c_ref2va768",
        "length": 124,
        "seed": 1,
        "ref_images": ["refs/face.png", "refs/body.png"],
        "ref_audios": [],
        "first_frame": None,
        "last_frame": None,
        "white_model": {"source": "white.png", "version": "v1"},
        "acceptance": {"requires_audio": False, "min_action_events": 0},
    }
    if include_previz:
        shot["previz_shot"] = "s01"
        shot["white_model"]["proxy"] = "other.mp4" if conflict else None
        if shot["white_model"]["proxy"] is None:
            del shot["white_model"]["proxy"]
    else:
        shot["white_model"]["proxy"] = "proxy.mp4"
    show = {
        "schema_version": 1,
        "project": "previz_test",
        "deliverable": {
            "duration_seconds": 5.0,
            "aspect": "16:9",
            "resolution": "1344x768",
            "fps": 24,
            "audio": "silent",
            "subtitles": None,
            "delivery_dir": "%USERPROFILE%/Downloads",
            "cover": False,
        },
        "defaults": {
            "mode": "ref2va",
            "template": "h3_c_ref2va768",
            "component_set": "auto",
            "length": 124,
            "fps": 24,
            "seed": 1,
            "resolution": "1344x768",
        },
        "shots": [shot],
    }
    if include_previz:
        show["previz_manifest"] = "previz_manifest.json"
    path = directory / "show.json"
    path.write_text(json.dumps(show), encoding="utf-8")
    return path


def _run(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        cwd=str(SCRIPTS),
    )


class ShowPrevizTests(unittest.TestCase):
    def test_validator_accepts_previz_shot(self):
        with tempfile.TemporaryDirectory() as directory:
            show = _project(Path(directory))
            completed = _run(VALIDATOR, "--spec", str(show), "--json")
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(completed.stdout)
            self.assertTrue(report["ok"])
            self.assertFalse(report["errors"])

    def test_validator_rejects_previz_without_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            show = _project(Path(directory), include_manifest=False)
            completed = _run(VALIDATOR, "--spec", str(show), "--json")
            self.assertNotEqual(completed.returncode, 0)

    def test_validator_rejects_conflicting_proxy(self):
        with tempfile.TemporaryDirectory() as directory:
            show = _project(Path(directory), conflict=True)
            completed = _run(VALIDATOR, "--spec", str(show), "--json")
            self.assertNotEqual(completed.returncode, 0)

    def test_validator_requires_white_model_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            show_path = _project(Path(directory))
            show = json.loads(show_path.read_text(encoding="utf-8"))
            show["shots"][0]["white_model"] = {}
            show_path.write_text(json.dumps(show), encoding="utf-8")
            completed = _run(VALIDATOR, "--spec", str(show_path), "--json")
            self.assertNotEqual(completed.returncode, 0)

    def test_single_shot_manifest_auto_binds(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            show_path = _project(base)
            show = json.loads(show_path.read_text(encoding="utf-8"))
            show["shots"][0].pop("previz_shot", None)
            show_path.write_text(json.dumps(show), encoding="utf-8")
            checked = _run(VALIDATOR, "--spec", str(show_path), "--json")
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            completed = _run(
                SHOWRUNNER,
                "--spec", str(show_path),
                "--dry-run", "--json",
                "--comfyui", str(base),
                "--manifest", str(base / "show_manifest.json"),
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            command = json.loads(completed.stdout)["shots"]["s01"]["command"]
            self.assertIn("--previz-manifest", command)
            self.assertIn("--previz-shot", command)

    def test_showrunner_uses_previz_flags(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            show = _project(base)
            completed = _run(
                SHOWRUNNER,
                "--spec", str(show),
                "--dry-run", "--json",
                "--comfyui", str(base),
                "--manifest", str(base / "show_manifest.json"),
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads(completed.stdout)
            command = result["shots"]["s01"]["command"]
            self.assertIn("--previz-manifest", command)
            self.assertIn("--previz-shot", command)
            self.assertNotIn("--ref-video", command)

    def test_showrunner_keeps_legacy_proxy_path(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            show = _project(base, include_previz=False)
            completed = _run(
                SHOWRUNNER,
                "--spec", str(show),
                "--dry-run", "--json",
                "--comfyui", str(base),
                "--manifest", str(base / "show_manifest.json"),
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads(completed.stdout)
            command = result["shots"]["s01"]["command"]
            self.assertIn("--ref-video", command)
            self.assertNotIn("--previz-manifest", command)


if __name__ == "__main__":
    unittest.main()
