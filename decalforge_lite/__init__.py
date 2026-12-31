# SPDX-License-Identifier: GPL-3.0-or-later

if "bpy" in locals():
    import importlib

    importlib.reload(presets)
    importlib.reload(engine)
    importlib.reload(stamper)
else:
    from . import engine, presets, stamper

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup
from mathutils import Vector

bl_info = {
    "name": "DecalForge Lite",
    "author": "PolyForgeWorks",
    "version": (2, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > DecalForge",
    "description": "Free Live GPU Curved-Surface Decal Stamper with Auto-Match Host Material (6 Procedural Decals, Blender 4.2 - 5.3+)",
    "category": "Object",
}


def _selected_decals(context):
    out = [o for o in context.selected_objects if o.get(engine.DECAL_TAG)]
    act = context.active_object
    if act and act.get(engine.DECAL_TAG) and act not in out:
        out.append(act)
    return out


def _on_decal_param_change(self, context):
    for d in _selected_decals(context):
        sw = d.modifiers.get("DFL_Shrinkwrap")
        if sw:
            sw.offset = self.surface_offset
        engine.apply_material_overrides(
            d,
            color=self.decal_color,
            metallic=self.decal_metallic,
            roughness=self.decal_roughness,
            depth=self.bump_depth,
        )


class DecalForgeLiteProps(PropertyGroup):
    preset_key: EnumProperty(name="Free Decal", items=presets.DECAL_ITEMS, default="HEX_BOLT")
    decal_scale: FloatProperty(name="Decal Size", default=0.22, min=0.01, max=5.0, precision=3)
    decal_rotation: FloatProperty(name="Rotation (deg)", default=0.0, min=-180.0, max=180.0)
    surface_offset: FloatProperty(name="Surface Offset", default=0.0025, min=0.0002, max=0.05, precision=4, update=_on_decal_param_change)
    auto_match_host: BoolProperty(
        name="Auto-Match Host Material",
        description="Sample target mesh color, metallic, and roughness automatically when stamping",
        default=True,
    )
    bump_depth: FloatProperty(name="Normal / Bump Depth", default=0.88, min=0.0, max=1.5, update=_on_decal_param_change)
    decal_color: FloatVectorProperty(name="Primary Color", subtype="COLOR", size=4, min=0.0, max=1.0, default=(0.28, 0.30, 0.34, 1.0), update=_on_decal_param_change)
    decal_metallic: FloatProperty(name="Metallic", default=0.85, min=0.0, max=1.0, update=_on_decal_param_change)
    decal_roughness: FloatProperty(name="Roughness", default=0.30, min=0.0, max=1.0, update=_on_decal_param_change)
    status_text: StringProperty(name="Status", default="Select a mesh and launch Live Stamp")


class DECALFORGELITE_OT_project_cursor(Operator):
    bl_idname = "decalforgelite.project_cursor"
    bl_label = "Project Decal at Cursor"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.decalforge_lite
        target = context.active_object
        if target and target.get(engine.DECAL_TAG):
            target = bpy.data.objects.get(target.get("dfl_target", "")) or target.parent
        if not target or target.type != "MESH":
            self.report({"WARNING"}, "Select a target mesh object first")
            return {"CANCELLED"}

        pdata = presets.DECAL_PRESETS[props.preset_key]
        inv_m = target.matrix_world.inverted()
        hit, loc_l, norm_l, f_idx = target.closest_point_on_mesh(inv_m @ context.scene.cursor.location)
        if hit:
            world_loc = target.matrix_world @ loc_l
            world_norm = (target.matrix_world.to_3x3().inverted().transposed() @ norm_l).normalized()
        else:
            world_loc = target.matrix_world.translation
            world_norm = Vector((0, 0, 1))
            f_idx = -1

        decal = engine.spawn_decal_on_target(
            context,
            target,
            world_loc,
            world_norm,
            props.preset_key,
            pdata,
            scale=props.decal_scale,
            offset=props.surface_offset,
            rotation_deg=props.decal_rotation,
            match_host=props.auto_match_host,
            face_index=f_idx,
        )
        bpy.ops.object.select_all(action="DESELECT")
        decal.select_set(True)
        context.view_layer.objects.active = decal
        props.status_text = f"Projected '{pdata['label']}' onto {target.name}"
        return {"FINISHED"}


class DECALFORGELITE_OT_match_host(Operator):
    bl_idname = "decalforgelite.match_host_material"
    bl_label = "Match Host Material"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_selected_decals(context))

    def execute(self, context):
        matched = 0
        for d in _selected_decals(context):
            target = bpy.data.objects.get(d.get("dfl_target", "")) or d.parent
            if not target or target.type != "MESH":
                continue
            inv_m = target.matrix_world.inverted()
            hit, _, _, f_idx = target.closest_point_on_mesh(inv_m @ d.matrix_world.translation)
            host = engine.sample_host_material(target, face_index=f_idx if hit else -1)
            if host:
                col, met, rgh = host
                engine.apply_material_overrides(d, color=col, metallic=met, roughness=rgh)
                matched += 1
        context.scene.decalforge_lite.status_text = f"Matched host material on {matched} decal(s)"
        return {"FINISHED"}


class DECALFORGELITE_OT_reproject(Operator):
    bl_idname = "decalforgelite.reproject"
    bl_label = "Re-Project to Surface"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_selected_decals(context))

    def execute(self, context):
        n = sum(1 for d in _selected_decals(context) if engine.reproject_decal_to_host(d))
        context.scene.decalforge_lite.status_text = f"Re-projected {n} decal(s)"
        return {"FINISHED"}


class DECALFORGELITE_PT_main(Panel):
    bl_label = "DecalForge Lite v2.0"
    bl_idname = "DECALFORGELITE_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "DecalForge"

    def draw(self, context):
        layout = self.layout
        props = context.scene.decalforge_lite

        box = layout.box()
        box.label(text="1. Free Procedural Decals (6 Built-In)", icon="MOD_SHRINKWRAP")
        box.prop(props, "preset_key", text="")
        col = box.column(align=True)
        col.prop(props, "decal_scale")
        col.prop(props, "decal_rotation")
        col.prop(props, "surface_offset")
        col.prop(props, "auto_match_host")

        row = box.row(align=True)
        row.scale_y = 1.35
        row.operator("decalforgelite.click_place", text="Live Interactive Stamp", icon="RESTRICT_SELECT_OFF")

        row2 = box.row(align=True)
        row2.operator("decalforgelite.project_cursor", text="Project at Cursor", icon="PIVOT_CURSOR")

        sel = _selected_decals(context)
        if sel:
            ibox = layout.box()
            ibox.label(text=f"2. Live Inspector ({len(sel)} selected)", icon="MATERIAL")
            icol = ibox.column(align=True)
            icol.prop(props, "bump_depth")
            icol.prop(props, "decal_color")
            icol.prop(props, "decal_metallic")
            icol.prop(props, "decal_roughness")
            irow = ibox.row(align=True)
            irow.operator("decalforgelite.match_host_material", icon="EYEDROPPER")
            irow.operator("decalforgelite.reproject", icon="SNAP_ON")

        if props.status_text:
            layout.label(text=props.status_text, icon="INFO")

        pbox = layout.box()
        pbox.label(text="DecalForge Pro v2.0 Unlocks:", icon="SOLO_ON")
        pbox.label(text="• 24 Decals (+Torx, TIG Weld, Rust, Chevrons)")
        pbox.label(text="• Live X/Y/Z Symmetry Stamping & Mirror")
        pbox.label(text="• 1-Click Edge-Loop Rivet & Seam Arrays")
        pbox.label(text="• Custom PNG / Stencil Importer + UE5 Freeze")
        prow = pbox.row()
        prow.scale_y = 1.25
        op = prow.operator("wm.url_open", text="Unlock Pro v2.0 — $14.25 (25% OFF)", icon="URL")
        op.url = "https://polyforgeworks.gumroad.com/l/decalforge-pro/DECAL25"

        fbox = layout.box()
        fbox.label(text="Need Help or Feature Request?", icon="HELP")
        fbox.label(text="Email: codesummer369@gmail.com")
        frow = fbox.row(align=True)
        eop = frow.operator("wm.url_open", text="Email Support", icon="GREASEPENCIL")
        eop.url = "mailto:codesummer369@gmail.com?subject=DecalForge%20Lite%20v2.0%20Feedback"
        gop = frow.operator("wm.url_open", text="GitHub Issues", icon="URL")
        gop.url = "https://github.com/PolyForgeWorks/DecalForge-Lite/issues"


CLASSES = (
    DecalForgeLiteProps,
    *stamper.CLASSES,
    DECALFORGELITE_OT_project_cursor,
    DECALFORGELITE_OT_match_host,
    DECALFORGELITE_OT_reproject,
    DECALFORGELITE_PT_main,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.decalforge_lite = bpy.props.PointerProperty(type=DecalForgeLiteProps)


def unregister():
    if hasattr(bpy.types.Scene, "decalforge_lite"):
        del bpy.types.Scene.decalforge_lite
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
