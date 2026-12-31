# SPDX-License-Identifier: GPL-3.0-or-later

"""DecalForge Lite v2.0 Core Engine (6 procedural decals + cavity AO + host material match)."""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector

COL_NAME = "DFL_DecalForge_Decals"
DECAL_TAG = "dfl_is_decal"


def ensure_collection(scene):
    col = bpy.data.collections.get(COL_NAME)
    if col is None:
        col = bpy.data.collections.new(COL_NAME)
        scene.collection.children.link(col)
    return col


def _create_subdivided_decal_mesh(name, size=0.25, cuts=8):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=cuts, y_segments=cuts, size=size * 0.5)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    inv = 1.0 / max(size, 1e-5)
    for face in bm.faces:
        face.smooth = True
        for loop in face.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.x * inv + 0.5, co.y * inv + 0.5)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def sample_host_material(target_obj, face_index=-1):
    mat = None
    if target_obj and target_obj.type == "MESH" and target_obj.material_slots:
        if 0 <= face_index < len(target_obj.data.polygons):
            m_idx = target_obj.data.polygons[face_index].material_index
            if 0 <= m_idx < len(target_obj.material_slots):
                mat = target_obj.material_slots[m_idx].material
        if mat is None:
            mat = target_obj.active_material or next(
                (s.material for s in target_obj.material_slots if s.material), None
            )

    if mat is None or not mat.use_nodes or mat.node_tree is None:
        return None
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return None

    def _read_color(sock):
        if not sock.is_linked:
            return tuple(sock.default_value)
        src = sock.links[0].from_node
        if src.type == "RGB":
            return tuple(src.outputs[0].default_value)
        if src.type == "MIX" and getattr(src, "data_type", "") == "RGBA":
            return tuple(src.inputs[6].default_value)
        if src.type == "VALTORGB" and src.color_ramp.elements:
            mid = src.color_ramp.elements[len(src.color_ramp.elements) // 2]
            return tuple(mid.color)
        return tuple(sock.default_value)

    def _read_float(sock):
        if not sock.is_linked:
            return float(sock.default_value)
        src = sock.links[0].from_node
        if src.type == "VALUE":
            return float(src.outputs[0].default_value)
        return float(sock.default_value)

    return (
        _read_color(bsdf.inputs["Base Color"]),
        max(0.0, min(1.0, _read_float(bsdf.inputs["Metallic"]))),
        max(0.04, min(1.0, _read_float(bsdf.inputs["Roughness"]))),
    )


def apply_material_overrides(decal_obj, *, color=None, metallic=None, roughness=None, depth=None):
    if not decal_obj or not decal_obj.active_material or not decal_obj.active_material.node_tree:
        return False
    nt = decal_obj.active_material.node_tree
    if depth is not None:
        bump = nt.nodes.get("DFL_Bump")
        if bump:
            bump.inputs["Strength"].default_value = float(depth)
    if color is not None:
        cmix = nt.nodes.get("DFL_ColorMix")
        if cmix:
            cmix.inputs[6].default_value = tuple(color)
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        if metallic is not None:
            bsdf.inputs["Metallic"].default_value = float(metallic)
        if roughness is not None:
            bsdf.inputs["Roughness"].default_value = float(roughness)
    return True


def _build_masks(nt, key, uv_sock):
    nodes, links = nt.nodes, nt.links

    sub = nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    links.new(uv_sock, sub.inputs[0])
    p = sub.outputs["Vector"]

    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(p, sep.inputs["Vector"])
    px, py = sep.outputs["X"], sep.outputs["Y"]

    abs_x = nodes.new("ShaderNodeMath")
    abs_x.operation = "ABSOLUTE"
    links.new(px, abs_x.inputs[0])

    abs_y = nodes.new("ShaderNodeMath")
    abs_y.operation = "ABSOLUTE"
    links.new(py, abs_y.inputs[0])

    rad = nodes.new("ShaderNodeVectorMath")
    rad.operation = "LENGTH"
    links.new(p, rad.inputs[0])
    r = rad.outputs["Value"]

    def smooth_lt(val_sock, edge, width=0.012):
        mr = nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs["From Min"].default_value = max(0.0, edge - width)
        mr.inputs["From Max"].default_value = edge + width
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        links.new(val_sock, mr.inputs["Value"])
        return mr.outputs["Result"]

    def smooth_box(half_w, half_h, width=0.012):
        mx = smooth_lt(abs_x.outputs[0], half_w, width)
        my = smooth_lt(abs_y.outputs[0], half_h, width)
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        links.new(mx, mul.inputs[0])
        links.new(my, mul.inputs[1])
        return mul.outputs[0]

    def math_op(op, a, b, clamp=True):
        m = nodes.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        if isinstance(a, (int, float)):
            m.inputs[0].default_value = a
        else:
            links.new(a, m.inputs[0])
        if isinstance(b, (int, float)):
            m.inputs[1].default_value = b
        else:
            links.new(b, m.inputs[1])
        return m.outputs[0]

    if key == "HEX_BOLT":
        outer = smooth_lt(r, 0.44, 0.014)
        bevel = smooth_lt(r, 0.36, 0.035)
        hx = math_op(
            "MAXIMUM",
            abs_x.outputs[0],
            math_op(
                "ADD",
                math_op("MULTIPLY", abs_x.outputs[0], 0.5, False),
                math_op("MULTIPLY", abs_y.outputs[0], 0.866, False),
                False,
            ),
            False,
        )
        socket = smooth_lt(hx, 0.19, 0.014)
        height = math_op("SUBTRACT", math_op("MULTIPLY", bevel, 0.88), math_op("MULTIPLY", socket, 0.82))
        return outer, height, socket

    elif key == "PHILLIPS_SCREW":
        outer = smooth_lt(r, 0.44, 0.014)
        dome = smooth_lt(r, 0.39, 0.05)
        cross = math_op("MAXIMUM", smooth_box(0.24, 0.055, 0.01), smooth_box(0.055, 0.24, 0.01))
        height = math_op("SUBTRACT", math_op("MULTIPLY", dome, 0.86), math_op("MULTIPLY", cross, 0.80))
        return outer, height, cross

    elif key == "VENT_SLOTS":
        outer = smooth_box(0.45, 0.42, 0.014)
        inner = smooth_box(0.39, 0.36, 0.014)
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Y"
        wave.wave_profile = "SAW"
        wave.inputs["Scale"].default_value = 9.0
        links.new(p, wave.inputs["Vector"])
        recess = math_op("MULTIPLY", inner, smooth_lt(wave.outputs["Fac"], 0.48, 0.05))
        height = math_op("SUBTRACT", math_op("MULTIPLY", outer, 0.84), math_op("MULTIPLY", recess, 0.80))
        return outer, height, recess

    elif key == "PANEL_SEAM":
        outer = smooth_box(0.47, 0.16, 0.012)
        groove = smooth_box(0.45, 0.045, 0.014)
        height = math_op("SUBTRACT", math_op("MULTIPLY", outer, 0.78), math_op("MULTIPLY", groove, 0.72))
        return outer, height, groove

    elif key == "ACCESS_HATCH":
        outer = smooth_box(0.46, 0.38, 0.012)
        seam = math_op("SUBTRACT", smooth_box(0.42, 0.34, 0.01), smooth_box(0.38, 0.30, 0.012))
        cx = math_op("SUBTRACT", abs_x.outputs[0], 0.30, False)
        cy = math_op("SUBTRACT", abs_y.outputs[0], 0.22, False)
        cr = math_op("POWER", math_op("ADD", math_op("MULTIPLY", cx, cx, False), math_op("MULTIPLY", cy, cy, False), False), 0.5, False)
        rivets = smooth_lt(cr, 0.045, 0.008)
        accent = math_op("MAXIMUM", seam, rivets)
        height = math_op("ADD", math_op("SUBTRACT", math_op("MULTIPLY", outer, 0.82), math_op("MULTIPLY", seam, 0.70)), math_op("MULTIPLY", rivets, 0.22))
        return outer, height, accent

    else:  # TECH_PORT
        outer = smooth_lt(r, 0.45, 0.014)
        ring = math_op("SUBTRACT", smooth_lt(r, 0.38, 0.012), smooth_lt(r, 0.28, 0.012))
        core = smooth_lt(r, 0.17, 0.012)
        accent = math_op("MAXIMUM", ring, core)
        height = math_op("SUBTRACT", math_op("MULTIPLY", outer, 0.86), math_op("MULTIPLY", accent, 0.78))
        return outer, height, accent


def create_decal_material(name, key, pdata, color=None, metallic=None, roughness=None, depth=None):
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True

    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (760, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    bsdf.inputs["Metallic"].default_value = pdata["metallic"] if metallic is None else metallic
    bsdf.inputs["Roughness"].default_value = pdata["roughness"] if roughness is None else roughness

    tc = nodes.new("ShaderNodeTexCoord")
    tc.location = (-980, 0)
    alpha_sock, height_sock, accent_sock = _build_masks(nt, key, tc.outputs["UV"])

    cmix = nodes.new("ShaderNodeMix")
    cmix.name = "DFL_ColorMix"
    cmix.data_type = "RGBA"
    cmix.inputs[6].default_value = tuple(pdata["color"] if color is None else color)
    cmix.inputs[7].default_value = tuple(pdata["accent"])
    cmix.location = (40, 160)
    links.new(accent_sock, cmix.inputs[0])

    ao_map = nodes.new("ShaderNodeMapRange")
    ao_map.clamp = True
    ao_map.inputs["From Min"].default_value = 0.05
    ao_map.inputs["From Max"].default_value = 0.72
    ao_map.inputs["To Min"].default_value = 0.35
    ao_map.inputs["To Max"].default_value = 1.0
    ao_map.location = (40, -10)
    links.new(height_sock, ao_map.inputs["Value"])

    ao_mul = nodes.new("ShaderNodeMix")
    ao_mul.data_type = "RGBA"
    ao_mul.blend_type = "MULTIPLY"
    ao_mul.inputs[0].default_value = 0.65
    ao_mul.location = (220, 150)
    links.new(cmix.outputs[2], ao_mul.inputs[6])
    links.new(ao_map.outputs["Result"], ao_mul.inputs[7])
    links.new(ao_mul.outputs[2], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.name = "DFL_Bump"
    bump.inputs["Strength"].default_value = pdata["depth"] if depth is None else depth
    bump.inputs["Distance"].default_value = 0.020
    bump.location = (180, -160)
    links.new(height_sock, bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    links.new(alpha_sock, bsdf.inputs["Alpha"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_tangent_quaternion(normal, rotation_deg=0.0):
    z = normal.normalized() if normal.length > 1e-5 else Vector((0, 0, 1))
    base_q = z.to_track_quat("Z", "Y")
    if abs(rotation_deg) > 1e-5:
        spin = Matrix.Rotation(math.radians(rotation_deg), 4, z).to_quaternion()
        return spin @ base_q
    return base_q


def spawn_decal_on_target(
    context,
    target_obj,
    location,
    normal,
    key,
    pdata,
    *,
    scale=None,
    offset=0.0025,
    rotation_deg=0.0,
    match_host=True,
    face_index=-1,
):
    col = ensure_collection(context.scene)
    sc = pdata["scale"] if scale is None else scale
    base_name = f"DFL_{key}"
    mesh = _create_subdivided_decal_mesh(f"{base_name}_Mesh", size=sc, cuts=8)
    decal = bpy.data.objects.new(base_name, mesh)
    col.objects.link(decal)

    n_vec = normal.normalized() if normal.length > 1e-5 else Vector((0, 0, 1))
    decal.rotation_mode = "QUATERNION"
    decal.rotation_quaternion = build_tangent_quaternion(n_vec, rotation_deg=rotation_deg)
    decal.location = location + n_vec * offset

    decal.parent = target_obj
    decal.matrix_parent_inverse = target_obj.matrix_world.inverted()

    sw = decal.modifiers.new(name="DFL_Shrinkwrap", type="SHRINKWRAP")
    sw.target = target_obj
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "ABOVE_SURFACE"
    sw.offset = offset

    dt = decal.modifiers.new(name="DFL_NormalMatch", type="DATA_TRANSFER")
    dt.object = target_obj
    dt.use_loop_data = True
    dt.data_types_loops = {"CUSTOM_NORMAL"}
    dt.loop_mapping = "POLYINTERP_NEAREST"
    decal.visible_shadow = False

    col_v = met_v = rgh_v = None
    if match_host:
        host = sample_host_material(target_obj, face_index=face_index)
        if host:
            col_v, met_v, rgh_v = host

    mat = create_decal_material(f"{base_name}_Mat", key, pdata, color=col_v, metallic=met_v, roughness=rgh_v)
    decal.data.materials.append(mat)

    decal[DECAL_TAG] = True
    decal["dfl_target"] = target_obj.name
    decal["dfl_preset"] = key
    return decal


def reproject_decal_to_host(decal_obj):
    target_obj = bpy.data.objects.get(decal_obj.get("dfl_target", "")) or decal_obj.parent
    if target_obj is None or target_obj.type != "MESH":
        return False
    inv_mw = target_obj.matrix_world.inverted()
    hit, loc_l, norm_l, _ = target_obj.closest_point_on_mesh(inv_mw @ decal_obj.matrix_world.translation)
    if not hit:
        return False
    w_loc = target_obj.matrix_world @ loc_l
    w_norm = (target_obj.matrix_world.to_3x3().inverted().transposed() @ norm_l).normalized()
    sw = decal_obj.modifiers.get("DFL_Shrinkwrap")
    off = sw.offset if sw else 0.0025
    _, _, scl = decal_obj.matrix_world.decompose()
    decal_obj.matrix_world = Matrix.LocRotScale(w_loc + w_norm * off, build_tangent_quaternion(w_norm), scl)
    return True
