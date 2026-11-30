r"""Focused unit tests for the workbench job state machine.

Run from D:\H3lite\workbench:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TMP = tempfile.TemporaryDirectory()
TMP_ROOT = Path(TMP.name)
PROJECTS = TMP_ROOT / "projects"
PROJECTS.mkdir()
os.environ["H3_WORKBENCH_JOBS"] = str(TMP_ROOT / "jobs.json")
os.environ["H3_WORKBENCH_PROJECTS"] = str(PROJECTS)
os.environ["H3_WORKBENCH_COMFYUI"] = str(TMP_ROOT / "comfyui")
os.environ["H3_WORKBENCH_QUEUE_GUARD"] = "1"
sys.path.insert(0, str(ROOT))
import server  # noqa: E402


class JobStateTests(unittest.TestCase):
    def setUp(self) -> None:
        with server.JOBS_LOCK:
            server.JOBS.clear()
        (PROJECTS / "demo").mkdir(exist_ok=True)
        (PROJECTS / "demo" / "prompts").mkdir(exist_ok=True)
        (PROJECTS / "demo" / "prompts" / "s01.txt").write_text(
            "subject_definitions: test\n", encoding="utf-8"
        )
        (PROJECTS / "demo" / "show.json").write_text(
            json.dumps({
                "shots": [{
                    "id": "s01",
                    "prompt": "prompts/s01.txt",
                    "mode": "t2v",
                    "template": "h3_c_t2va768",
                    "length": 124,
                    "seed": 1,
                    "resolution": "1344x768",
                    "profile": "quality",
                }]
            }),
            encoding="utf-8",
        )

    def _job(self, **overrides):
        job = {
            "id": "job1",
            "name": "",
            "state": "queued_or_running",
            "created_at": server._now(),
            "updated_at": server._now(),
            "elapsed_seconds": 10,
            "log": [],
            "outputs": [],
            "meta": {
                "project": str(PROJECTS / "demo"),
                "show": str(PROJECTS / "demo" / "show.json"),
                "shot_id": "s01",
                "length": 124,
                "resolution": "1344x768",
                "profile": "quality",
            },
        }
        job.update(overrides)
        return job

    def test_profile_aware_timeout(self):
        fast = self._job(meta={"length": 124, "resolution": "640x352", "profile": "fast"})
        quality = self._job()
        self.assertLess(server._job_timeout_seconds(fast), server._job_timeout_seconds(quality))
        self.assertEqual(server._job_timeout_seconds(quality), 20 * 60)

    def test_build_command_replaces_steps_with_profile(self):
        job = self._job()
        command, meta = server._build_command(
            PROJECTS / "demo",
            PROJECTS / "demo" / "show.json",
            "s01",
            profile_override="fast",
        )
        self.assertIn("--profile", command)
        self.assertEqual(command[command.index("--profile") + 1], "fast")
        self.assertNotIn("--steps", command)
        self.assertEqual(meta["profile"], "fast")
        self.assertIsNone(meta["steps"])

    def test_queue_guard_blocks_active_job(self):
        with server.JOBS_LOCK:
            server.JOBS["job1"] = self._job()
        with mock.patch.object(server, "_comfy_queue_ids", return_value=(set(), set())):
            self.assertIn("还有 1 条任务", server._queue_busy_message() or "")
        with server.JOBS_LOCK:
            server.JOBS.clear()
        with mock.patch.object(server, "_comfy_queue_ids", return_value=(set(), set())):
            self.assertIsNone(server._queue_busy_message())

    def test_queue_guard_blocks_comfyui_queue(self):
        with mock.patch.object(server, "_comfy_queue_ids", return_value=({"running-1"}, {"pending-1"})):
            message = server._queue_busy_message() or ""
        self.assertIn("ComfyUI 队列", message)
        self.assertIn("运行 1 / 排队 1", message)

    def test_retry_uses_fast_profile_and_keeps_lineage(self):
        job = self._job(state="failed", prompt_id="prompt-1")
        with server.JOBS_LOCK:
            server.JOBS["job1"] = job
        with mock.patch.object(server, "_start_job", return_value={"id": "new-job"}) as start:
            result = server._retry_job("job1", profile_override="fast")
        self.assertEqual(result["id"], "new-job")
        self.assertEqual(start.call_args.kwargs["profile_override"], "fast")
        self.assertEqual(start.call_args.kwargs["retry_of"], "job1")

    def test_take_overrides_build_command(self):
        project = PROJECTS / "demo"
        run_dir = project / "runs_workbench" / "run1"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "prompt.txt").write_text("snapshot", encoding="utf-8")
        (project / "refs").mkdir(exist_ok=True)
        (project / "refs" / "ref.png").write_bytes(b"png")
        (project / "previz").mkdir(exist_ok=True)
        (project / "previz" / "previz_manifest.json").write_text("{}", encoding="utf-8")
        command, meta = server._build_command(
            project,
            project / "show.json",
            "s01",
            "runs_workbench/run1/prompt.txt",
            overrides={
                "template": "h3_c_ref2va768",
                "resolution": "1344x768",
                "length": 124,
                "seed": 11,
                "fps": 24,
                "profile": "quality",
                "steps": None,
                "ref_images": ["refs/ref.png"],
                "previz_manifest": "previz/previz_manifest.json",
                "previz_shot": "s01",
                "white_model": None,
            },
        )
        self.assertIn("--prompt-file", command)
        self.assertEqual(command[command.index("--prompt-file") + 1], str((run_dir / "prompt.txt").resolve()))
        self.assertEqual(command[command.index("--seed") + 1], "11")
        self.assertEqual(command[command.index("--workflow-template") + 1], "h3_c_ref2va768")
        self.assertIn("--ref-image", command)
        self.assertIn("--previz-manifest", command)
        self.assertNotIn("--ref-video", command)
        self.assertEqual(meta["mode"], "ref2va")

    def test_create_draft_with_assets(self):
        source = TMP_ROOT / "draft_ref.png"
        source.write_bytes(b"png")
        manifest = TMP_ROOT / "draft_previz.json"
        manifest.write_text(json.dumps({"shots": [{"shot_id": "s01"}]}), encoding="utf-8")
        result = server.create_draft_project({
            "title": "QA draft",
            "description": "",
            "idea": "a test shot",
            "duration_s": 5,
            "aspect": "16:9",
            "quality": "standard",
            "reference_paths": [str(source)],
            "previz_manifest": str(manifest),
        }, created_by="test")
        project = Path(result["project"]["path"])
        self.assertTrue((project / "refs" / "draft_ref.png").is_file())
        self.assertTrue((project / "previz" / "draft_previz.json").is_file())
        show = result["show"]
        self.assertEqual(show.get("previz_manifest"), "previz/draft_previz.json")
        self.assertEqual(show["shots"][0]["ref_images"], ["refs/draft_ref.png"])
        self.assertEqual(show["shots"][0]["mode"], "ref2va")

    def test_chain_shot_uses_ref_video_over_top_level_previz(self):
        project = PROJECTS / "demo"
        (project / "previz").mkdir(exist_ok=True)
        (project / "previz" / "manifest.json").write_text("{}", encoding="utf-8")
        (project / "previz" / "chain.mp4").write_bytes(b"video")
        (project / "show.json").write_text(json.dumps({
            "previz_manifest": "previz/manifest.json",
            "shots": [{
                "id": "s01",
                "prompt": "prompts/s01.txt",
                "mode": "ref2va",
                "template": "h3_c_ref2va768",
                "length": 124,
                "seed": 1,
                "resolution": "1344x768",
                "previz_manifest": None,
                "previz_shot": None,
                "white_model": {"proxy": "previz/chain.mp4"},
            }],
        }), encoding="utf-8")
        command, _ = server._build_command(project, project / "show.json", "s01")
        self.assertIn("--ref-video", command)
        self.assertNotIn("--previz-manifest", command)

    def test_import_asset_and_previz_update(self):
        project = PROJECTS / "demo"
        source = TMP_ROOT / "ref source.png"
        source.write_bytes(b"png")
        imported = server.import_asset(str(project), str(source), "ref")
        self.assertEqual(imported["path"], "refs/ref source.png")
        manifest = TMP_ROOT / "previz.json"
        manifest.write_text(json.dumps({"shots": [{"shot_id": "s02"}]}), encoding="utf-8")
        imported_manifest = server.import_asset(str(project), str(manifest), "previz_manifest")
        show = server.update_shot(str(project), str(project / "show.json"), "s01", {
            "ref_images": [imported["path"]],
            "previz_manifest": imported_manifest["path"],
        })
        self.assertEqual(show["previz_manifest"], imported_manifest["path"])
        shot = next(item for item in show["shots"] if item["id"] == "s01")
        self.assertEqual(shot["previz_shot"], "s02")
        self.assertEqual(shot["ref_images"], [imported["path"]])

    def test_take_from_job_and_accept(self):
        project = PROJECTS / "demo"
        run_dir = project / "runs_workbench" / "run1"
        run_dir.mkdir(parents=True)
        (project / "refs").mkdir(exist_ok=True)
        (project / "refs" / "ref.png").write_bytes(b"png")
        (project / "previz").mkdir(exist_ok=True)
        (project / "previz" / "previz_manifest.json").write_text("{}", encoding="utf-8")
        prompt_snapshot = run_dir / "prompt.txt"
        prompt_snapshot.write_text("snapshot", encoding="utf-8")
        output = TMP_ROOT / "take.mp4"
        output.write_bytes(b"video")
        manifest = {
            "prompt_path": str(prompt_snapshot),
            "prompt_sha256": "abc",
            "seed": 7,
            "profile": "quality",
            "width": 1344,
            "height": 768,
            "length": 124,
            "fps": 24.0,
            "reference_images": [str(project / "refs" / "ref.png")],
            "previz_manifest": str(project / "previz" / "previz_manifest.json"),
            "previz_shot": "s01",
            "outputs": [{"path": str(output), "exists": True}],
        }
        manifest_path = run_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        job = self._job(
            state="success",
            output=str(output),
            run_manifest=str(manifest_path),
            command=["python", "h3_generate.py", "--workflow-template", "h3_c_ref2va768"],
        )
        job["meta"]["template"] = "h3_c_ref2va768"
        job["meta"]["mode"] = "ref2va"
        with server.JOBS_LOCK:
            server.JOBS["job1"] = job
        take = server._take_from_job(job)
        self.assertIsNotNone(take)
        self.assertEqual(take["prompt"], "runs_workbench/run1/prompt.txt")
        self.assertEqual(take["ref_images"], ["refs/ref.png"])
        self.assertEqual(take["previz_manifest"], "previz/previz_manifest.json")
        self.assertEqual(take["mode"], "ref2va")
        self.assertEqual(take["seed"], 7)
        server._record_take(job)
        result = server.accept_take(str(project), "s01", take["id"], True)
        self.assertTrue(result["takes"][0]["accepted"])
        with mock.patch.object(server, "_start_job", return_value={"id": "new"}) as start:
            server.rerun_take(str(project), "s01", take["id"], seed=11)
        overrides = start.call_args.kwargs["overrides"]
        self.assertEqual(overrides["seed"], 11)
        self.assertEqual(overrides["template"], "h3_c_ref2va768")
        self.assertEqual(overrides["ref_images"], ["refs/ref.png"])
        deleted = server.delete_take(str(project), "s01", take["id"])
        self.assertEqual(deleted["takes"], [])
        synced = server._sync_project_takes(project, persist=False)
        self.assertEqual(synced["shots"].get("s01", []), [])

    def test_start_job_refuses_when_busy(self):
        with server.JOBS_LOCK:
            server.JOBS["job1"] = self._job()
        with mock.patch.object(server, "_comfy_queue_ids", return_value=(set(), set())):
            with self.assertRaises(server.QueueBusy):
                server._start_job(
                    PROJECTS / "demo",
                    PROJECTS / "demo" / "show.json",
                    "s01",
                )

    def test_cancel_job_marks_cancelled_and_interrupts(self):
        job = self._job(prompt_id="prompt-1")
        with server.JOBS_LOCK:
            server.JOBS["job1"] = job
        with mock.patch.object(server, "_comfy_cancel", return_value=(True, "")):
            result = server._cancel_job("job1")
        self.assertEqual(result["job"]["state"], "cancelled")
        self.assertTrue(result["comfyui_cancelled"])

    def test_reconcile_recovers_success(self):
        job = self._job(prompt_id="prompt-1", run_manifest=str(TMP_ROOT / "manifest.json"))
        output = TMP_ROOT / "out.mp4"
        output.write_bytes(b"not a real mp4")
        with server.JOBS_LOCK:
            server.JOBS["job1"] = job
        status = {
            "complete": True,
            "state": "success",
            "outputs": [{
                "path": str(output),
                "exists": True,
                "has_video": True,
                "video_width": 1344,
                "video_height": 768,
            }],
        }
        with mock.patch.object(server, "_query_status", return_value=status), \
             mock.patch.object(server, "_make_contact", return_value=None):
            server._reconcile_jobs()
        self.assertEqual(job["state"], "success")
        self.assertEqual(job["output"], str(output))
        self.assertTrue(job.get("finished_at"))

    def test_reconcile_marks_lost_job_interrupted(self):
        job = self._job(prompt_id="prompt-1")
        with server.JOBS_LOCK:
            server.JOBS["job1"] = job
        with mock.patch.object(server, "_query_status", return_value={"complete": False, "state": "running"}), \
             mock.patch.object(server, "_comfy_queue_ids", return_value=(set(), set())):
            server._reconcile_jobs()
        self.assertEqual(job["state"], "interrupted")
        self.assertEqual(job.get("error_kind"), "restart_lost")


if __name__ == "__main__":
    unittest.main()
