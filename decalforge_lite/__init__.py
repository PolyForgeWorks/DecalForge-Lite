# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "DecalForge Lite",
    "author": "PolyForgeWorks",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > DecalForge",
    "description": "Free 1-Click Non-Destructive Curved-Surface Procedural Decals (6 Built-In, Shrinkwrap + Normal Transfer) for Blender 4.2 - 5.3+",
    "category": "Object",
}

import bpy
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup
from bpy_extras import view3d_utils
from mathutils import Vector

from . import engine, presets


def _get_active_decal(context):
    obj = context.active_object
    if obj and obj.get(engine.DECAL_TAG):
        return obj
    return None


def _on_decal_param_change(self, context):
    d = _get_active_decal(context)
    if not d:
        return
    sw = d.modifiers.get("DFL_Shrinkwrap")
    if sw:
        sw.offset = self.surface_offset
    if d.active_material and d.active_material.node_tree:
        nt = d.active_material.node_tree
        bump = nt.nodes.get("DFL_Bump")
        if bump:
            bump.inputs["Strength"].default_value = self.bump_depth
        cmix = nt.nodes.get("DFL_ColorMix")
        if cmix:
            cmix.inputs[6].default_value = tuple(self.decal_color)
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Metallic"].default_value = self.decal_metallic
            bsdf.inputs["Roughness"].default_value = self.decal_roughness


class DecalForgeLiteProps(PropertyGroup):
    preset_key: EnumProperty(name="Free Decal", items=presets.DECAL_ITEMS, default="HEX_BOLT")
    decal_scale: FloatProperty(name="Decal Size", default=0.22, min=0.01, max=5.0, precision=3)
    decal_rotation: FloatProperty(name="Rotation (deg)", default=0.0, min=-180.0, max=180.0)
    surface_offset: FloatProperty(name="Surface Offset", default=0.0025, min=0.0002, max=0.05, precision=4, update=_on_decal_param_change)
    bump_depth: FloatProperty(name="Normal / Bump Depth", default=0.85, min=0.0, max=1.5, update=_on_decal_param_change)
    decal_color: FloatVectorProperty(name="Primary Color", subtype="COLOR", size=4, min=0.0, max=1.0, default=(0.28, 0.30, 0.34, 1.0), update=_on_decal_param_change)
    decal_metallic: FloatProperty(name="Metallic", default=0.85, min=0.0, max=1.0, update=_on_decal_param_change)
    decal_roughness: FloatProperty(name="Roughness", default=0.32, min=0.0, max=1.0, update=_on_decal_param_change)
    status_text: StringProperty(name="Status", default="Select a mesh & click Project or Click-to-Stamp")


class DECALFORGELITE_OT_project_cursor(Operator):
    bl_idname = "decalforgelite.project_cursor"
    bl_label = "Project Decal to Surface"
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
        hit, loc_l, norm_l, _ = target.closest_point_on_mesh(inv_m @ context.scene.cursor.location)
        if hit:
            world_loc = target.matrix_world @ loc_l
            world_norm = (target.matrix_world.to_3x3().inverted().transposed() @ norm_l).normalized()
        else:
            world_loc = target.matrix_world.translation
            world_norm = Vector((0, 0, 1))

        decal = engine.spawn_decal_on_target(
            context, target, world_loc, world_norm, props.preset_key, pdata,
            scale=props.decal_scale, offset=props.surface_offset, rotation_deg=props.decal_rotation,
        )
        bpy.ops.object.select_all(action="DESELECT")
        decal.select_set(True)
        context.view_layer.objects.active = decal
        props.status_text = f"Projected '{pdata['label']}' onto {target.name}"
        return {"FINISHED"}


class DECALFORGELITE_OT_click_place(Operator):
    bl_idname = "decalforgelite.click_place"
    bl_label = "Interactive Click-to-Stamp"
    bl_options = {"REGISTER", "UNDO"}

    def modal(self, context, event):
        if event.type in {"RIGHTMOUSE", "ESC"}:
            context.area.header_text_set(None)
            context.scene.decalforge_lite.status_text = "Click-to-Stamp finished"
            return {"FINISHED"}

        if event.type == "LEFTMOUSE" and event.value == "PRESS":
            region = context.region
            rv3d = context.region_data
            coord = (event.mouse_region_x, event.mouse_region_y)
            ray_origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
            ray_dir = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
            depsgraph = context.evaluated_depsgraph_get()
            hit, loc, norm, _, obj, _ = context.scene.ray_cast(depsgraph, ray_origin, ray_dir)
            if hit and obj and obj.type == "MESH" and not obj.get(engine.DECAL_TAG):
                props = context.scene.decalforge_lite
                pdata = presets.DECAL_PRESETS[props.preset_key]
                engine.spawn_decal_on_target(
                    context, obj, loc, norm, props.preset_key, pdata,
                    scale=props.decal_scale, offset=props.surface_offset, rotation_deg=props.decal_rotation,
                )
                props.status_text = f"Stamped '{pdata['label']}' on {obj.name}"
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}

    def invoke(self, context, event):
        if context.area.type != "VIEW_3D":
            self.report({"WARNING"}, "Run from 3D Viewport")
            return {"CANCELLED"}
        context.area.header_text_set("DecalForge Lite Stamp Mode: LEFT-CLICK mesh to stamp | RIGHT-CLICK/ESC to exit")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


class DECALFORGELITE_PT_main(Panel):
    bl_label = "DecalForge Lite"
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

        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("decalforgelite.project_cursor", text="Project at Cursor", icon="PIVOT_CURSOR")

        row2 = box.row(align=True)
        row2.scale_y = 1.25
        row2.operator("decalforgelite.click_place", text="Click-to-Stamp on Mesh", icon="RESTRICT_SELECT_OFF")

        if _get_active_decal(context):
            ibox = layout.box()
            ibox.label(text="2. Live Active Decal Controls", icon="MATERIAL")
            icol = ibox.column(align=True)
            icol.prop(props, "bump_depth")
            icol.prop(props, "decal_color")
            icol.prop(props, "decal_metallic")
            icol.prop(props, "decal_roughness")

        if props.status_text:
            layout.label(text=props.status_text, icon="INFO")

        # Direct Lite-user exclusive 25% OFF Pro upgrade link (no nagware/popups)
        pbox = layout.box()
        pbox.label(text="Pro Unlocks 12 More Decals + Power Tools:", icon="SOLO_ON")
        pbox.label(text="• Hazard Stripes, Cyber LED, Battle Damage")
        pbox.label(text="• Custom PNG Importer  • X/Y/Z Mirror")
        pbox.label(text="• 1-Click Freeze for UE5/Unity/Godot")
        prow = pbox.row()
        prow.scale_y = 1.25
        op = prow.operator("wm.url_open", text="Unlock Pro — $14.25 (25% OFF)", icon="URL")
        op.url = "https://polyforgeworks.gumroad.com/l/decalforge-pro/DECAL25"

        # Clean Support & Feedback contact
        fbox = layout.box()
        fbox.label(text="Need Help or Feature Request?", icon="HELP")
        fbox.label(text="Email: codesummer369@gmail.com")
        frow = fbox.row(align=True)
        eop = frow.operator("wm.url_open", text="Email Support", icon="GREASEPENCIL")
        eop.url = "mailto:codesummer369@gmail.com?subject=DecalForge%20Lite%20Feedback"
        gop = frow.operator("wm.url_open", text="GitHub Issues", icon="URL")
        gop.url = "https://github.com/PolyForgeWorks/DecalForge-Lite/issues"


CLASSES = (
    DecalForgeLiteProps,
    DECALFORGELITE_OT_project_cursor,
    DECALFORGELITE_OT_click_place,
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
