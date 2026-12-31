# SPDX-License-Identifier: GPL-3.0-or-later

"""Live 3D Viewport GPU/BLF Interactive Modal Stamper for DecalForge Lite v2.0."""

import math
import blf
import bpy
import gpu
from bpy.types import Operator
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector

from . import engine, presets


def _reticle_segments_3d(loc, rot_q, size):
    h = size * 0.5
    m = Matrix.LocRotScale(loc, rot_q, Vector((1.0, 1.0, 1.0)))

    def _pt(x, y):
        return m @ Vector((x, y, 0.0))

    c0, c1, c2, c3 = _pt(-h, -h), _pt(h, -h), _pt(h, h), _pt(-h, h)
    segs = [c0, c1, c1, c2, c2, c3, c3, c0]
    cr = h * 0.28
    segs.extend([_pt(-cr, 0.0), _pt(cr, 0.0), _pt(0.0, -cr), _pt(0.0, cr)])
    ay0, ay1, ah = h * 0.45, h * 0.92, h * 0.22
    segs.extend([
        _pt(0.0, ay0), _pt(0.0, ay1),
        _pt(0.0, ay1), _pt(-ah, ay1 - ah),
        _pt(0.0, ay1), _pt(ah, ay1 - ah),
    ])
    rad = h * 0.86
    for i in range(24):
        a0 = (i / 24) * math.tau
        a1 = ((i + 1) / 24) * math.tau
        segs.append(_pt(math.cos(a0) * rad, math.sin(a0) * rad))
        segs.append(_pt(math.cos(a1) * rad, math.sin(a1) * rad))
    return segs


def _draw_view_3d(op, context):
    if not op._hit_valid or op._hit_obj is None:
        return
    try:
        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    except Exception:
        return
    props = context.scene.decalforge_lite
    loc = op._hit_loc + op._hit_norm * (props.surface_offset + 0.002)
    rot_q = engine.build_tangent_quaternion(op._hit_norm, rotation_deg=props.decal_rotation)
    segs = _reticle_segments_3d(loc, rot_q, props.decal_scale)

    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.line_width_set(2.0)
    batch = batch_for_shader(shader, "LINES", {"pos": segs})
    shader.bind()
    shader.uniform_float("color", (0.20, 0.82, 1.0, 0.95))
    batch.draw(shader)
    gpu.state.line_width_set(1.0)
    gpu.state.blend_set("NONE")


def _draw_hud_2d(op, context):
    region = context.region
    if region is None:
        return
    props = context.scene.decalforge_lite
    label = presets.DECAL_PRESETS[props.preset_key]["label"]
    match_str = "ON" if props.auto_match_host else "OFF"
    line1 = f"DecalForge Lite  |  {label}  |  Size: {props.decal_scale:.3f}  |  Rot: {props.decal_rotation:.0f} deg  |  Host Match: {match_str}"
    line2 = "[LMB] Stamp   [Wheel] Size   [Q/E] Rotate   [[/]] Preset   [M] Host Match   [Backspace] Undo   [RMB/ESC] Exit"

    font_id = 0
    blf.size(font_id, 14)
    w1, h1 = blf.dimensions(font_id, line1)
    blf.size(font_id, 12)
    w2, h2 = blf.dimensions(font_id, line2)

    box_w = max(w1, w2) + 32
    box_h = h1 + h2 + 24
    x0 = max(16.0, (region.width - box_w) * 0.5)
    y0 = 24.0

    try:
        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
        verts = ((x0, y0), (x0 + box_w, y0), (x0 + box_w, y0 + box_h), (x0, y0 + box_h))
        batch = batch_for_shader(shader, "TRI_FAN", {"pos": verts})
        gpu.state.blend_set("ALPHA")
        shader.bind()
        shader.uniform_float("color", (0.07, 0.09, 0.12, 0.84))
        batch.draw(shader)
        gpu.state.blend_set("NONE")
    except Exception:
        pass

    blf.size(font_id, 14)
    blf.color(font_id, 0.94, 0.97, 1.0, 1.0)
    blf.position(font_id, x0 + 16, y0 + h2 + 16, 0)
    blf.draw(font_id, line1)

    blf.size(font_id, 12)
    blf.color(font_id, 0.68, 0.76, 0.86, 0.95)
    blf.position(font_id, x0 + 16, y0 + 8, 0)
    blf.draw(font_id, line2)


class DECALFORGELITE_OT_click_place(Operator):
    bl_idname = "decalforgelite.click_place"
    bl_label = "Interactive Live Stamp"
    bl_description = "Hover over any mesh with a live 3D reticle to scale, rotate, and stamp curved decals"
    bl_options = {"REGISTER", "UNDO"}

    def _cleanup(self, context):
        if getattr(self, "_handle_3d", None) is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle_3d, "WINDOW")
            self._handle_3d = None
        if getattr(self, "_handle_2d", None) is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle_2d, "WINDOW")
            self._handle_2d = None
        if context.area:
            context.area.header_text_set(None)
            context.area.tag_redraw()

    def _update_raycast(self, context, event):
        region, rv3d = context.region, context.region_data
        if region is None or rv3d is None:
            self._hit_valid = False
            return
        coord = (event.mouse_region_x, event.mouse_region_y)
        ray_origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
        ray_dir = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
        depsgraph = context.evaluated_depsgraph_get()
        hit, loc, norm, face_idx, obj, _ = context.scene.ray_cast(depsgraph, ray_origin, ray_dir)
        if hit and obj and obj.type == "MESH" and not obj.get(engine.DECAL_TAG):
            self._hit_valid = True
            self._hit_loc = loc.copy()
            self._hit_norm = norm.normalized()
            self._hit_face = face_idx
            self._hit_obj = obj
        else:
            self._hit_valid = False
            self._hit_obj = None

    def modal(self, context, event):
        props = context.scene.decalforge_lite

        if event.type in {"RIGHTMOUSE", "ESC"}:
            self._cleanup(context)
            props.status_text = f"Stamped {self._stamp_count} decal(s)"
            return {"FINISHED"}

        if event.type == "MOUSEMOVE":
            self._update_raycast(context, event)
            if context.area:
                context.area.tag_redraw()
            return {"RUNNING_MODAL"}

        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            direction = 1.0 if event.type == "WHEELUPMOUSE" else -1.0
            if event.alt:
                props.surface_offset = max(0.0002, min(0.05, props.surface_offset + direction * 0.0005))
            elif event.shift:
                props.decal_rotation = ((props.decal_rotation + direction * 5.0 + 180.0) % 360.0) - 180.0
            else:
                factor = 1.12 if direction > 0 else (1.0 / 1.12)
                props.decal_scale = max(0.01, min(5.0, props.decal_scale * factor))
            if context.area:
                context.area.tag_redraw()
            return {"RUNNING_MODAL"}

        if event.value == "PRESS":
            if event.type in {"Q", "E"}:
                step = -15.0 if event.type == "Q" else 15.0
                props.decal_rotation = ((props.decal_rotation + step + 180.0) % 360.0) - 180.0
                context.area.tag_redraw()
                return {"RUNNING_MODAL"}

            if event.type in {"LEFT_BRACKET", "RIGHT_BRACKET"}:
                keys = presets.PRESET_KEYS
                cur = keys.index(props.preset_key) if props.preset_key in keys else 0
                props.preset_key = keys[(cur + (1 if event.type == "RIGHT_BRACKET" else -1)) % len(keys)]
                context.area.tag_redraw()
                return {"RUNNING_MODAL"}

            if event.type == "M":
                props.auto_match_host = not props.auto_match_host
                context.area.tag_redraw()
                return {"RUNNING_MODAL"}

            if event.type == "BACK_SPACE" and self._history:
                ob = self._history.pop()
                if ob and ob.name in bpy.data.objects:
                    bpy.data.objects.remove(ob, do_unlink=True)
                self._stamp_count = max(0, self._stamp_count - 1)
                context.area.tag_redraw()
                return {"RUNNING_MODAL"}

            if event.type == "LEFTMOUSE":
                self._update_raycast(context, event)
                if self._hit_valid and self._hit_obj is not None:
                    pdata = presets.DECAL_PRESETS[props.preset_key]
                    d = engine.spawn_decal_on_target(
                        context,
                        self._hit_obj,
                        self._hit_loc,
                        self._hit_norm,
                        props.preset_key,
                        pdata,
                        scale=props.decal_scale,
                        offset=props.surface_offset,
                        rotation_deg=props.decal_rotation,
                        match_host=props.auto_match_host,
                        face_index=self._hit_face,
                    )
                    self._history.append(d)
                    self._stamp_count += 1
                    props.status_text = f"Stamped '{pdata['label']}' ({self._stamp_count} total)"
                    context.area.tag_redraw()
                return {"RUNNING_MODAL"}

        return {"PASS_THROUGH"}

    def invoke(self, context, event):
        if context.area is None or context.area.type != "VIEW_3D":
            self.report({"WARNING"}, "Run Live Stamp from the 3D Viewport")
            return {"CANCELLED"}
        self._hit_valid = False
        self._hit_loc = Vector((0.0, 0.0, 0.0))
        self._hit_norm = Vector((0.0, 0.0, 1.0))
        self._hit_face = -1
        self._hit_obj = None
        self._history = []
        self._stamp_count = 0
        self._handle_3d = bpy.types.SpaceView3D.draw_handler_add(_draw_view_3d, (self, context), "WINDOW", "POST_VIEW")
        self._handle_2d = bpy.types.SpaceView3D.draw_handler_add(_draw_hud_2d, (self, context), "WINDOW", "POST_PIXEL")
        context.area.header_text_set("DecalForge Lite Live Stamp: LMB Stamp | Wheel Size | Q/E Rotate | [/] Preset | Backspace Undo | RMB/ESC Exit")
        self._update_raycast(context, event)
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}


CLASSES = (DECALFORGELITE_OT_click_place,)
