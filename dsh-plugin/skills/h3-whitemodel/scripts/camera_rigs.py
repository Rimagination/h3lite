#!/usr/bin/env python3
"""bpy-side camera rig application for ShotSpec plans.

This module only runs inside Blender. ``shot_spec.py`` owns the schema and the
deterministic camera math; this file resolves scene objects, creates cameras,
applies the plan per frame, and optionally writes keyframes.

Target resolution: if a plan names ``target_object`` and did not set an explicit
``target_point``, the object's world-space bounding-box centre is used. The
bundle is resolved once at the current frame, so animated targets should be
frozen or pre-baked before building the plan.
"""
from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Quaternion, Vector

import shot_spec

SENSOR_WIDTH_MM = 36.0


def _target_objects(name: str) -> list[Any]:
    obj = bpy.data.objects.get(name)
    if obj is not None:
        return [obj]
    # Procedural figures are built from parts named "Attacker_head", etc.
    prefix = name.rstrip("_") + "_"
    return [
        candidate for candidate in bpy.data.objects
        if candidate.type == "MESH" and candidate.name.startswith(prefix)
    ]


def _bounds(objects: list[Any]) -> tuple[Vector, float]:
    corners = [
        item.matrix_world @ Vector(corner)
        for item in objects
        for corner in item.bound_box
    ]
    centre = sum(corners, Vector()) / len(corners)
    height = max(corner.z for corner in corners) - min(corner.z for corner in corners)
    return centre, height


def resolve_target(plan: dict[str, Any]) -> tuple[tuple[float, float, float], float | None]:
    """Return the target world point and, when available, the object's height."""
    camera = plan["camera"]
    name = camera.get("target_object")
    height = None
    if name:
        objects = _target_objects(name)
        if not objects:
            if not camera.get("target_explicit"):
                raise RuntimeError(f"target_object {name!r} not found (and no {name}_* meshes)")
        else:
            centre, height = _bounds(objects)
            if not camera.get("target_explicit"):
                return (centre.x, centre.y, centre.z), height
    point = camera.get("target_point") or (0.0, 0.0, 0.0)
    return tuple(float(v) for v in point), height  # type: ignore[return-value]


def current_object_center(name: str | None) -> Vector | None:
    """Evaluate an object/prefix bbox centre at the current scene frame."""
    if not name:
        return None
    objects = _target_objects(name)
    if not objects:
        return None
    centre, _ = _bounds(objects)
    return centre


def _bind_ots(plan: dict[str, Any]) -> dict[str, Any]:
    """Place the camera behind the foreground subject's shoulder."""
    camera = plan["camera"]
    foreground_name = camera["foreground_object"]
    foreground_objects = _target_objects(foreground_name)
    if not foreground_objects:
        raise RuntimeError(f"foreground_object {foreground_name!r} not found (and no {foreground_name}_* meshes)")
    foreground, foreground_height = _bounds(foreground_objects)
    target_point, target_height = resolve_target(plan)
    target = Vector(target_point)
    target_height = target_height or 1.7

    back = Vector((foreground.x - target.x, foreground.y - target.y, 0.0))
    if back.length < 1e-4:
        back = Vector((0.0, 1.0, 0.0))
    back.normalize()
    right = Vector((-back.y, back.x, 0.0))
    side = 1.0 if str(camera["angle"]).endswith("_r") else -1.0
    behind = float(camera.get("shoulder_back_m") or 0.65 * foreground_height)
    lateral = float(camera.get("shoulder_side_m") or 0.65 * foreground_height)
    position = foreground + back * behind + right * side * lateral
    position.z = foreground.z + 0.25 * foreground_height
    look = target + Vector((0.0, 0.0, 0.15 * target_height))
    offset = position - look
    distance = max(offset.length, 0.5)
    azimuth = math.degrees(math.atan2(offset.x, -offset.y))
    elevation = math.degrees(math.asin(max(-1.0, min(1.0, offset.z / distance))))
    return shot_spec.with_camera_pose(
        plan,
        target_point=(look.x, look.y, look.z),
        azimuth_deg=azimuth,
        elevation_deg=elevation,
        distance_m=distance,
        subject_height=target_height,
        follow_object=foreground_name,
        follow_base_point=(foreground.x, foreground.y, foreground.z),
        extra={
            "ots": True,
            "foreground_point": [foreground.x, foreground.y, foreground.z],
            "foreground_height": foreground_height,
        },
    )


def bind_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Resolve targets and, for OTS angles, build a foreground-shoulder camera."""
    camera = plan["camera"]
    if camera.get("foreground_object") and camera.get("angle") in ("over_shoulder_l", "over_shoulder_r"):
        return _bind_ots(plan)
    point, height = resolve_target(plan)
    return shot_spec.with_target(plan, point, height)


def ensure_camera(name: str) -> Any:
    cam = bpy.data.objects.get(name)
    if cam is not None and cam.type == "CAMERA":
        return cam
    data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    return cam


def apply_plan(cam: Any, plan: dict[str, Any], frame: int, keyframe: bool = True) -> None:
    """Place the camera for a 0-based shot frame."""
    frames = max(int(plan["frames"]), 1)
    t = frame / max(frames - 1, 1)
    position, target = shot_spec.sample_at(plan, t)
    position = Vector(position)
    target = Vector(target)
    if plan["camera"].get("follow_target"):
        follow_name = plan["camera"].get("follow_object") or plan["camera"].get("target_object")
        follow_base = plan["camera"].get("follow_base_point") or plan["camera"].get("target_point")
        current = current_object_center(follow_name)
        if current is not None and follow_base is not None:
            delta = current - Vector(follow_base)
            position = position + delta
            target = target + delta
    cam.location = position
    direction = target - position
    quat = direction.to_track_quat("-Z", "Y")
    roll = float(plan["camera"].get("roll_deg", 0.0))
    if abs(roll) > 1e-9:
        quat = quat @ Quaternion((0.0, 0.0, 1.0), math.radians(roll))
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = quat
    cam.data.lens = float(plan["camera"]["lens_mm"])
    cam.data.sensor_width = SENSOR_WIDTH_MM
    if keyframe:
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def configure_workbench(scene: Any, shading: str = "MATERIAL", single_color=(0.68, 0.68, 0.68)) -> None:
    scene.render.engine = "BLENDER_WORKBENCH"
    display = scene.display.shading
    display.light = "STUDIO"
    display.color_type = shading
    if shading == "SINGLE":
        display.single_color = single_color
    display.show_cavity = True
    display.cavity_type = "BOTH"
    display.show_shadows = True
    display.background_type = "WORLD"
    if hasattr(display, "show_outline"):
        display.show_outline = True


def configure_render(scene: Any, resolution: tuple[int, int], fps: float) -> None:
    scene.render.resolution_x = int(resolution[0])
    scene.render.resolution_y = int(resolution[1])
    scene.render.resolution_percentage = 100
    fps_int = max(int(round(float(fps))), 1)
    scene.render.fps = fps_int
    scene.render.fps_base = float(fps) / fps_int
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False


def frame_range(plan: dict[str, Any]) -> tuple[int, int]:
    return 0, max(int(plan["frames"]) - 1, 0)
