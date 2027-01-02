# SPDX-License-Identifier: GPL-3.0-or-later

"""ToonForge Lite v2.0 Core NPR Shader & Shadow-Free Outline Engine (Blender 4.2 - 5.3+).

v2.0 Upgrades:
- Light-Hue Preserving Cel Shading ('Light Color Tint')
- Smart Emissive & Glass Protection (never turns lamps, screens or clear windows into opaque clay)
- Smarter tiny-prop outline clamping + auto-skip on emissive & glass meshes
"""

import math
import bpy
from mathutils import Vector

CORE_GROUP_NAME = "ToonForge_Lite_Core_v2"
NODE_NAME_CORE = "TF_Lite_Core"
NODE_NAME_BACKUP = "TFL_Orig_Surface_Backup"
OUTLINE_MOD_NAME = "TF_Lite_Outline"
OUTLINE_MAT_NAME = "TF_Lite_Ink"
LIGHT_COL_NAME = "TF_Lite_Lights"
WORLD_NAME = "TF_Lite_Sky"
FACE_NORMAL_MOD_NAME = "TFL_AnimeFaceNormals"


def _mix_rgba(nt, blend_type="MIX", clamp_factor=True):
    node = nt.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    node.clamp_factor = clamp_factor
    return node, node.inputs[0], node.inputs[6], node.inputs[7], node.outputs[2]


def _math(nt, op, clamp=False, val0=None, val1=None):
    node = nt.nodes.new("ShaderNodeMath")
    node.operation = op
    node.use_clamp = clamp
    if val0 is not None:
        node.inputs[0].default_value = val0
    if val1 is not None:
        node.inputs[1].default_value = val1
    return node


def _smooth_step(nt, value_sock, threshold_sock, softness_sock):
    half_soft = _math(nt, "MULTIPLY", val1=0.5)
    nt.links.new(softness_sock, half_soft.inputs[0])
    safe_half = _math(nt, "MAXIMUM", val1=0.002)
    nt.links.new(half_soft.outputs[0], safe_half.inputs[0])

    lo = _math(nt, "SUBTRACT", clamp=True)
    nt.links.new(threshold_sock, lo.inputs[0])
    nt.links.new(safe_half.outputs[0], lo.inputs[1])

    hi = _math(nt, "ADD", clamp=True)
    nt.links.new(threshold_sock, hi.inputs[0])
    nt.links.new(safe_half.outputs[0], hi.inputs[1])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.interpolation_type = "SMOOTHSTEP"
    nt.links.new(value_sock, mr.inputs["Value"])
    nt.links.new(lo.outputs[0], mr.inputs["From Min"])
    nt.links.new(hi.outputs[0], mr.inputs["From Max"])
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    return mr.outputs["Result"]


def _add_socket(iface, name, socket_type, default=None, min_val=None, max_val=None, in_out="INPUT"):
    sock = iface.new_socket(name=name, in_out=in_out, socket_type=socket_type)
    if default is not None and hasattr(sock, "default_value"):
        sock.default_value = default
    if min_val is not None and hasattr(sock, "min_value"):
        sock.min_value = min_val
    if max_val is not None and hasattr(sock, "max_value"):
        sock.max_value = max_val
    return sock


def ensure_lite_core_group():
    existing = bpy.data.node_groups.get(CORE_GROUP_NAME)
    if existing is not None:
        return existing

    ng = bpy.data.node_groups.new(name=CORE_GROUP_NAME, type="ShaderNodeTree")
    iface = ng.interface

    _add_socket(iface, "Base Color", "NodeSocketColor", (0.78, 0.36, 0.24, 1.0))
    _add_socket(iface, "Highlight Tint", "NodeSocketColor", (1.0, 0.99, 0.94, 1.0))
    _add_socket(iface, "Shadow Tint", "NodeSocketColor", (0.44, 0.34, 0.66, 1.0))
    _add_socket(iface, "Deep Shadow Tint", "NodeSocketColor", (0.18, 0.12, 0.38, 1.0))
    _add_socket(iface, "Light Color Tint", "NodeSocketFloat", 0.72, 0.0, 1.0)
    _add_socket(iface, "Shadow Threshold", "NodeSocketFloat", 0.44, 0.05, 0.95)
    _add_socket(iface, "Shadow Softness", "NodeSocketFloat", 0.014, 0.002, 0.5)
    _add_socket(iface, "Deep Threshold", "NodeSocketFloat", 0.16, 0.01, 0.7)
    _add_socket(iface, "Brush Strength", "NodeSocketFloat", 0.0, 0.0, 0.6)
    _add_socket(iface, "Brush Scale", "NodeSocketFloat", 6.0, 1.0, 60.0)
    _add_socket(iface, "Rim Strength", "NodeSocketFloat", 0.85, 0.0, 2.0)
    _add_socket(iface, "Rim Width", "NodeSocketFloat", 0.28, 0.05, 0.9)
    _add_socket(iface, "Rim Softness", "NodeSocketFloat", 0.025, 0.005, 0.4)
    _add_socket(iface, "Rim Color", "NodeSocketColor", (1.0, 0.97, 0.85, 1.0))
    _add_socket(iface, "Specular Strength", "NodeSocketFloat", 0.78, 0.0, 2.0)
    _add_socket(iface, "Specular Size", "NodeSocketFloat", 0.18, 0.02, 0.7)
    _add_socket(iface, "Specular Softness", "NodeSocketFloat", 0.015, 0.004, 0.3)
    _add_socket(iface, "Specular Color", "NodeSocketColor", (1.0, 0.99, 0.95, 1.0))
    _add_socket(iface, "AO Strength", "NodeSocketFloat", 0.35, 0.0, 1.0)
    _add_socket(iface, "Shader", "NodeSocketShader", in_out="OUTPUT")

    nodes, links = ng.nodes, ng.links
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")
    tc = nodes.new("ShaderNodeTexCoord")

    diff = nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    s2rgb_diff = nodes.new("ShaderNodeShaderToRGB")
    links.new(diff.outputs["BSDF"], s2rgb_diff.inputs["Shader"])
    bw_diff = nodes.new("ShaderNodeRGBToBW")
    links.new(s2rgb_diff.outputs["Color"], bw_diff.inputs["Color"])

    # v2.0 Normalized Light Chromaticity Preservation
    safe_luma = _math(ng, "MAXIMUM", val1=0.05)
    links.new(bw_diff.outputs["Val"], safe_luma.inputs[0])
    sep_lc = nodes.new("ShaderNodeSeparateColor")
    links.new(s2rgb_diff.outputs["Color"], sep_lc.inputs["Color"])
    comb_lc = nodes.new("ShaderNodeCombineColor")
    for ch in ("Red", "Green", "Blue"):
        div_n = _math(ng, "DIVIDE")
        links.new(sep_lc.outputs[ch], div_n.inputs[0])
        links.new(safe_luma.outputs[0], div_n.inputs[1])
        cl_lo = _math(ng, "MAXIMUM", val1=0.42)
        links.new(div_n.outputs[0], cl_lo.inputs[0])
        cl_hi = _math(ng, "MINIMUM", val1=1.42)
        links.new(cl_lo.outputs[0], cl_hi.inputs[0])
        links.new(cl_hi.outputs[0], comb_lc.inputs[ch])

    luma_trust = nodes.new("ShaderNodeMapRange")
    luma_trust.clamp = True
    luma_trust.inputs["From Min"].default_value = 0.02
    luma_trust.inputs["From Max"].default_value = 0.25
    links.new(bw_diff.outputs["Val"], luma_trust.inputs["Value"])

    lc_amt = _math(ng, "MULTIPLY", clamp=True)
    links.new(gin.outputs["Light Color Tint"], lc_amt.inputs[0])
    links.new(luma_trust.outputs["Result"], lc_amt.inputs[1])

    _, flh, alh, blh, lit_light_hue = _mix_rgba(ng, "MIX")
    links.new(lc_amt.outputs[0], flh)
    alh.default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(comb_lc.outputs["Color"], blh)

    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.only_local = True
    ao.inputs["Distance"].default_value = 0.5
    ao_inv = _math(ng, "SUBTRACT", clamp=True, val0=1.0)
    links.new(ao.outputs["AO"], ao_inv.inputs[1])
    ao_sc = _math(ng, "MULTIPLY", clamp=True)
    links.new(ao_inv.outputs[0], ao_sc.inputs[0])
    links.new(gin.outputs["AO Strength"], ao_sc.inputs[1])
    ao_fac = _math(ng, "SUBTRACT", clamp=True, val0=1.0)
    links.new(ao_sc.outputs[0], ao_fac.inputs[1])

    lum_ao = _math(ng, "MULTIPLY", clamp=True)
    links.new(bw_diff.outputs["Val"], lum_ao.inputs[0])
    links.new(ao_fac.outputs[0], lum_ao.inputs[1])

    bmap = nodes.new("ShaderNodeMapping")
    bmap.inputs["Scale"].default_value = (1.0, 3.2, 1.0)
    bmap.inputs["Rotation"].default_value = (0.35, 0.0, 0.55)
    links.new(tc.outputs["Object"], bmap.inputs["Vector"])
    bnoise = nodes.new("ShaderNodeTexNoise")
    bnoise.inputs["Detail"].default_value = 2.2
    bnoise.inputs["Roughness"].default_value = 0.45
    links.new(bmap.outputs["Vector"], bnoise.inputs["Vector"])
    links.new(gin.outputs["Brush Scale"], bnoise.inputs["Scale"])
    bcent = _math(ng, "SUBTRACT", val1=0.5)
    links.new(bnoise.outputs["Fac"], bcent.inputs[0])
    boff = _math(ng, "MULTIPLY")
    links.new(bcent.outputs[0], boff.inputs[0])
    links.new(gin.outputs["Brush Strength"], boff.inputs[1])

    lum_w = _math(ng, "ADD", clamp=True)
    links.new(lum_ao.outputs[0], lum_w.inputs[0])
    links.new(boff.outputs[0], lum_w.inputs[1])

    lit_mask = _smooth_step(ng, lum_w.outputs[0], gin.outputs["Shadow Threshold"], gin.outputs["Shadow Softness"])
    mid_mask = _smooth_step(ng, lum_w.outputs[0], gin.outputs["Deep Threshold"], gin.outputs["Shadow Softness"])

    _, f10, a10, b10, res_lit0 = _mix_rgba(ng, "MULTIPLY")
    f10.default_value = 1.0
    links.new(gin.outputs["Base Color"], a10)
    links.new(gin.outputs["Highlight Tint"], b10)

    _, f1, a1, b1, res_lit = _mix_rgba(ng, "MULTIPLY")
    f1.default_value = 1.0
    links.new(res_lit0, a1)
    links.new(lit_light_hue, b1)

    _, f2, a2, b2, res_sh = _mix_rgba(ng, "MULTIPLY")
    f2.default_value = 1.0
    links.new(gin.outputs["Base Color"], a2)
    links.new(gin.outputs["Shadow Tint"], b2)

    _, f3, a3, b3, res_dsh = _mix_rgba(ng, "MULTIPLY")
    f3.default_value = 1.0
    links.new(gin.outputs["Base Color"], a3)
    links.new(gin.outputs["Deep Shadow Tint"], b3)

    _, fb1, ab1, bb1, band1 = _mix_rgba(ng, "MIX")
    links.new(mid_mask, fb1)
    links.new(res_dsh, ab1)
    links.new(res_sh, bb1)

    _, fb2, ab2, bb2, cel_col = _mix_rgba(ng, "MIX")
    links.new(lit_mask, fb2)
    links.new(band1, ab2)
    links.new(res_lit, bb2)

    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    r_th = _math(ng, "SUBTRACT", clamp=True, val0=1.0)
    links.new(gin.outputs["Rim Width"], r_th.inputs[1])
    r_edge = _smooth_step(ng, lw.outputs["Facing"], r_th.outputs[0], gin.outputs["Rim Softness"])
    r_lit = _math(ng, "MULTIPLY", clamp=True)
    links.new(r_edge, r_lit.inputs[0])
    links.new(lit_mask, r_lit.inputs[1])
    r_fac = _math(ng, "MULTIPLY", clamp=True)
    links.new(r_lit.outputs[0], r_fac.inputs[0])
    links.new(gin.outputs["Rim Strength"], r_fac.inputs[1])

    _, fr, ar, br, col_rim = _mix_rgba(ng, "ADD", clamp_factor=False)
    links.new(r_fac.outputs[0], fr)
    links.new(cel_col, ar)
    links.new(gin.outputs["Rim Color"], br)

    gloss = nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    gloss.inputs["Roughness"].default_value = 0.28
    s2rgb_sp = nodes.new("ShaderNodeShaderToRGB")
    links.new(gloss.outputs["BSDF"], s2rgb_sp.inputs["Shader"])
    bw_sp = nodes.new("ShaderNodeRGBToBW")
    links.new(s2rgb_sp.outputs["Color"], bw_sp.inputs["Color"])
    sp_th = _math(ng, "SUBTRACT", clamp=True, val0=1.0)
    links.new(gin.outputs["Specular Size"], sp_th.inputs[1])
    sp_step = _smooth_step(ng, bw_sp.outputs["Val"], sp_th.outputs[0], gin.outputs["Specular Softness"])
    sp_fac = _math(ng, "MULTIPLY", clamp=True)
    links.new(sp_step, sp_fac.inputs[0])
    links.new(gin.outputs["Specular Strength"], sp_fac.inputs[1])

    _, fs, as_, bs, final_col = _mix_rgba(ng, "ADD", clamp_factor=False)
    links.new(sp_fac.outputs[0], fs)
    links.new(col_rim, as_)
    links.new(gin.outputs["Specular Color"], bs)

    em = nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    links.new(final_col, em.inputs["Color"])
    links.new(em.outputs["Emission"], gout.inputs["Shader"])
    return ng


def find_lite_node(mat):
    if mat is None or not mat.node_tree:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "GROUP" and n.node_tree and n.node_tree.name in (CORE_GROUP_NAME, "ToonForge_Lite_Core"):
            return n
    return None


def classify_material(mat):
    if mat is None or not mat.node_tree:
        return "STANDARD"
    nt = mat.node_tree
    out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out_n is None:
        out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out_n is None:
        return "STANDARD"

    backup = nt.nodes.get(NODE_NAME_BACKUP)
    orig_n = None
    if backup and backup.inputs[0].is_linked:
        orig_n = backup.inputs[0].links[0].from_node
    elif out_n.inputs["Surface"].is_linked:
        orig_n = out_n.inputs["Surface"].links[0].from_node

    if orig_n is not None and orig_n.type == "EMISSION":
        return "PURE_EMISSIVE"

    for n in nt.nodes:
        if n.type == "BSDF_GLASS":
            return "GLASS"
        if n.type == "BSDF_PRINCIPLED":
            tw = n.inputs.get("Transmission Weight") or n.inputs.get("Transmission")
            if tw is not None and (tw.is_linked or tw.default_value > 0.35):
                return "GLASS"
            em_s = n.inputs.get("Emission Strength")
            if em_s is not None and (em_s.is_linked or em_s.default_value > 0.05):
                em_c = n.inputs.get("Emission Color") or n.inputs.get("Emission")
                if em_c is not None and (em_c.is_linked or sum(em_c.default_value[:3]) > 0.02):
                    return "HYBRID_EMISSIVE"
    return "STANDARD"


def convert_material_to_toon(mat, preset_dict):
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links

    kind = classify_material(mat)
    # Lite v2.0 automatically protects pure emissive & glass materials from turning into opaque clay!
    if kind in ("PURE_EMISSIVE", "GLASS"):
        return kind

    ng = ensure_lite_core_group()
    out_node = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out_node is None:
        out_node = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out_node is None:
        out_node = nodes.new("ShaderNodeOutputMaterial")

    tf_node = find_lite_node(mat)
    if tf_node is not None and tf_node.node_tree.name != CORE_GROUP_NAME:
        tf_node.node_tree = ng

    if tf_node is None:
        if nodes.get(NODE_NAME_BACKUP) is None and out_node.inputs["Surface"].is_linked:
            rr = nodes.new("NodeReroute")
            rr.name = NODE_NAME_BACKUP
            rr.location = (out_node.location.x - 120, out_node.location.y - 240)
            links.new(out_node.inputs["Surface"].links[0].from_socket, rr.inputs[0])

        orig_color = None
        orig_link = None
        orig_alpha_link = None
        orig_em_col = None
        orig_em_link = None
        orig_em_str = 0.0
        orig_em_str_link = None
        for n in nodes:
            if n.type == "BSDF_PRINCIPLED":
                bc = n.inputs.get("Base Color")
                if bc is not None:
                    if bc.is_linked:
                        orig_link = bc.links[0].from_socket
                    else:
                        orig_color = tuple(bc.default_value)
                al = n.inputs.get("Alpha")
                if al is not None and al.is_linked:
                    orig_alpha_link = al.links[0].from_socket
                if kind == "HYBRID_EMISSIVE":
                    ec = n.inputs.get("Emission Color") or n.inputs.get("Emission")
                    es = n.inputs.get("Emission Strength")
                    if ec is not None:
                        if ec.is_linked:
                            orig_em_link = ec.links[0].from_socket
                        else:
                            orig_em_col = tuple(ec.default_value)
                    if es is not None:
                        if es.is_linked:
                            orig_em_str_link = es.links[0].from_socket
                        else:
                            orig_em_str = float(es.default_value)
                break

        tf_node = nodes.new("ShaderNodeGroup")
        tf_node.name = NODE_NAME_CORE
        tf_node.label = "ToonForge Lite Core v2"
        tf_node.node_tree = ng
        tf_node.location = (out_node.location.x - 320, out_node.location.y + 180)
        if orig_link is not None:
            links.new(orig_link, tf_node.inputs["Base Color"])
        elif orig_color is not None:
            tf_node.inputs["Base Color"].default_value = orig_color

        final_sock = tf_node.outputs["Shader"]
        if kind == "HYBRID_EMISSIVE" and (orig_em_link or orig_em_col):
            em_n = nodes.new("ShaderNodeEmission")
            em_n.name = "ToonForge_EmissivePreserved"
            if orig_em_link is not None:
                links.new(orig_em_link, em_n.inputs["Color"])
            else:
                em_n.inputs["Color"].default_value = orig_em_col
            if orig_em_str_link is not None:
                links.new(orig_em_str_link, em_n.inputs["Strength"])
            else:
                em_n.inputs["Strength"].default_value = max(0.2, orig_em_str)
            add_s = nodes.new("ShaderNodeAddShader")
            add_s.name = "ToonForge_EmissiveAdd"
            links.new(final_sock, add_s.inputs[0])
            links.new(em_n.outputs["Emission"], add_s.inputs[1])
            final_sock = add_s.outputs["Shader"]

        if orig_alpha_link is not None:
            tr = nodes.new("ShaderNodeBsdfTransparent")
            tr.name = "ToonForge_AlphaTrans"
            mix_a = nodes.new("ShaderNodeMixShader")
            mix_a.name = "ToonForge_AlphaMix"
            links.new(orig_alpha_link, mix_a.inputs["Fac"])
            links.new(tr.outputs["BSDF"], mix_a.inputs[1])
            links.new(final_sock, mix_a.inputs[2])
            final_sock = mix_a.outputs["Shader"]

        links.new(final_sock, out_node.inputs["Surface"])

    mapping = {
        "Highlight Tint": "highlight_tint",
        "Shadow Tint": "shadow_tint",
        "Deep Shadow Tint": "deep_shadow_tint",
        "Light Color Tint": "light_color_tint",
        "Shadow Threshold": "shadow_threshold",
        "Shadow Softness": "shadow_softness",
        "Deep Threshold": "deep_threshold",
        "Brush Strength": "brush_strength",
        "Brush Scale": "brush_scale",
        "Rim Strength": "rim_strength",
        "Rim Width": "rim_width",
        "Rim Softness": "rim_softness",
        "Rim Color": "rim_color",
        "Specular Strength": "spec_strength",
        "Specular Size": "spec_size",
        "Specular Softness": "spec_softness",
        "Specular Color": "spec_color",
        "AO Strength": "ao_strength",
    }
    for sock_name, key in mapping.items():
        if sock_name in tf_node.inputs and key in preset_dict:
            tf_node.inputs[sock_name].default_value = preset_dict[key]
    return "CONVERTED"


def revert_material_to_pbr(mat):
    if mat is None or not mat.node_tree:
        return False
    nt = mat.node_tree
    tf_node = find_lite_node(mat)
    if tf_node is None:
        return False
    out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    backup = nt.nodes.get(NODE_NAME_BACKUP)
    if out_node:
        if backup and backup.inputs[0].is_linked:
            nt.links.new(backup.inputs[0].links[0].from_socket, out_node.inputs["Surface"])
        else:
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    nt.nodes.remove(tf_node)
    for aux_name in ("ToonForge_AlphaMix", "ToonForge_AlphaTrans", "ToonForge_EmissiveAdd", "ToonForge_EmissivePreserved", NODE_NAME_BACKUP):
        aux = nt.nodes.get(aux_name)
        if aux is not None:
            nt.nodes.remove(aux)
    return True


def ensure_outline_material(color=(0.10, 0.05, 0.16, 1.0)):
    mat = bpy.data.materials.get(OUTLINE_MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(name=OUTLINE_MAT_NAME)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.use_backface_culling = True
    if hasattr(mat, "use_backface_culling_shadow"):
        mat.use_backface_culling_shadow = True
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True

    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(em.outputs["Emission"], mix_sh.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def _should_skip_outline(obj):
    mats = [s.material for s in obj.material_slots if s.material and s.material.name != OUTLINE_MAT_NAME]
    if mats:
        if all(m.node_tree and m.node_tree.nodes.get("ToonForge_AlphaMix") is not None for m in mats):
            return True
        if {classify_material(m) for m in mats}.issubset({"PURE_EMISSIVE", "GLASS"}):
            return True
    nm = obj.name.lower()
    return any(k in nm for k in ("eyelash", "eyebrow", "highlight", "cornea", "iris", "bokeh", "backdrop", "skyline", "lantern", "bulb", "windowglass"))


def apply_outline(obj, thickness=0.008, color=(0.10, 0.05, 0.16, 1.0)):
    if obj is None or obj.type != "MESH":
        return None
    if _should_skip_outline(obj):
        remove_outline(obj)
        return None
    ink = ensure_outline_material(color)
    if len(obj.data.materials) == 0:
        obj.data.materials.append(bpy.data.materials.new(f"{obj.name}_Base"))
    ink_idx = next((i for i, m in enumerate(obj.data.materials) if m == ink), None)
    if ink_idx is None:
        obj.data.materials.append(ink)
        ink_idx = len(obj.data.materials) - 1
    dims = obj.dimensions
    diag = (dims.x ** 2 + dims.y ** 2 + dims.z ** 2) ** 0.5
    ratio = 0.0020 if diag < 0.45 else 0.0028
    safe_t = min(abs(thickness), max(0.0006, diag * ratio)) if diag > 1e-4 else abs(thickness)
    mod = obj.modifiers.get(OUTLINE_MOD_NAME) or obj.modifiers.new(OUTLINE_MOD_NAME, "SOLIDIFY")
    mod.thickness = -safe_t
    mod.offset = 1.0
    mod.use_even_offset = True
    mod.use_rim = False
    mod.use_flip_normals = True
    mod.material_offset = ink_idx
    return mod


def remove_outline(obj):
    if obj and obj.type == "MESH":
        mod = obj.modifiers.get(OUTLINE_MOD_NAME)
        if mod:
            obj.modifiers.remove(mod)
            return True
    return False


def setup_npr_scene(context):
    scene = context.scene
    engines = {e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items}
    if "BLENDER_EEVEE_NEXT" in engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in engines:
        scene.render.engine = "BLENDER_EEVEE"
    try:
        vts = {e.identifier for e in scene.view_settings.bl_rna.properties["view_transform"].enum_items}
        if "Standard" in vts:
            scene.view_settings.view_transform = "Standard"
    except Exception:
        pass

    col = bpy.data.collections.get(LIGHT_COL_NAME)
    if col is None:
        col = bpy.data.collections.new(LIGHT_COL_NAME)
        scene.collection.children.link(col)
    else:
        for o in list(col.objects):
            d = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if d and d.users == 0:
                bpy.data.lights.remove(d)

    sun = bpy.data.lights.new("TF_Lite_KeySun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(1.2)
    sun.color = (1.0, 0.97, 0.90)
    sun_obj = bpy.data.objects.new("TF_Lite_KeySun", sun)
    sun_obj.rotation_euler = (Vector((0, 0, 1)) - Vector((-4.5, -5.0, 4.8))).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(sun_obj)

    world = bpy.data.worlds.get(WORLD_NAME) or bpy.data.worlds.new(WORLD_NAME)
    if not world.node_tree:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_l = nt.nodes.new("ShaderNodeBackground")
    bg_l.inputs["Color"].default_value = (0.55, 0.62, 0.80, 1.0)
    bg_l.inputs["Strength"].default_value = 0.14
    bg_c = nt.nodes.new("ShaderNodeBackground")
    bg_c.inputs["Strength"].default_value = 0.95
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.86, 0.94, 1.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (0.18, 0.50, 0.92, 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg_c.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_l.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_c.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    scene.world = world


def update_lite_sun_direction(azimuth_deg=-42.0, elevation_deg=38.0, soft_shadow=False):
    sun_obj = bpy.data.objects.get("TF_Lite_KeySun")
    if sun_obj is None or sun_obj.type != "LIGHT":
        return False
    az = math.radians(azimuth_deg)
    el = math.radians(max(5.0, min(85.0, elevation_deg)))
    src = Vector((
        math.cos(el) * math.sin(az),
        -math.cos(el) * math.cos(az),
        math.sin(el),
    ))
    sun_obj.rotation_euler = (-src).to_track_quat("-Z", "Y").to_euler()
    sun_obj.data.angle = math.radians(12.0 if soft_shadow else 1.2)
    return True


def _face_proxy_name(obj):
    return f"TFL_FaceNormalProxy_{obj.name}"


def apply_face_normal_fix(context, obj, smoothness=0.85):
    if obj is None or obj.type != "MESH":
        return None
    proxy_name = _face_proxy_name(obj)
    proxy = bpy.data.objects.get(proxy_name)
    if proxy is None:
        pts = [Vector(c) for c in obj.bound_box]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr_local = (mn + mx) * 0.5
        radius = max(0.15, (mx - mn).length * 0.55)

        mesh = bpy.data.meshes.new(f"{proxy_name}_Mesh")
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=radius)
        bm.to_mesh(mesh)
        bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = True

        proxy = bpy.data.objects.new(proxy_name, mesh)
        context.scene.collection.objects.link(proxy)
        proxy.parent = obj
        proxy.location = ctr_local
        proxy.hide_viewport = True
        proxy.hide_render = True
        proxy.display_type = "WIRE"

    mod = obj.modifiers.get(FACE_NORMAL_MOD_NAME) or obj.modifiers.new(FACE_NORMAL_MOD_NAME, "DATA_TRANSFER")
    mod.object = proxy
    mod.use_loop_data = True
    mod.data_types_loops = {"CUSTOM_NORMAL"}
    mod.loop_mapping = "POLYINTERP_NEAREST"
    mod.mix_mode = "REPLACE"
    mod.mix_factor = max(0.0, min(1.0, float(smoothness)))
    try:
        idx = list(obj.modifiers).index(mod)
        if idx > 0:
            obj.modifiers.move(idx, 0)
    except Exception:
        pass
    return mod


def update_face_normal_smoothness(obj, smoothness):
    if obj and obj.type == "MESH":
        mod = obj.modifiers.get(FACE_NORMAL_MOD_NAME)
        if mod:
            mod.mix_factor = max(0.0, min(1.0, float(smoothness)))
            return True
    return False


def remove_face_normal_fix(obj):
    if obj is None or obj.type != "MESH":
        return False
    removed = False
    mod = obj.modifiers.get(FACE_NORMAL_MOD_NAME)
    if mod:
        obj.modifiers.remove(mod)
        removed = True
    proxy = bpy.data.objects.get(_face_proxy_name(obj))
    if proxy:
        data = proxy.data
        bpy.data.objects.remove(proxy, do_unlink=True)
        if data and data.users == 0:
            bpy.data.meshes.remove(data)
        removed = True
    return removed
