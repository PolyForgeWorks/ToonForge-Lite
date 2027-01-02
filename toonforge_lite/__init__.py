# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "ToonForge Lite",
    "author": "PolyForgeWorks",
    "version": (2, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > ToonForge",
    "description": "Free 1-Click Anime & Ghibli Cel Shader (Light-Hue Preserving, Emissive/Glass-Safe Outlines & Face Normals)",
    "category": "Material",
}

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

from . import engine, presets


def _on_outline_change(self, context):
    if self.use_outline:
        for obj in context.selected_objects:
            if obj.type == "MESH" and obj.modifiers.get(engine.OUTLINE_MOD_NAME):
                engine.apply_outline(obj, thickness=self.outline_thickness, color=tuple(self.outline_color))
        mat = bpy.data.materials.get(engine.OUTLINE_MAT_NAME)
        if mat and mat.node_tree:
            em = next((n for n in mat.node_tree.nodes if n.type == "EMISSION"), None)
            if em:
                em.inputs["Color"].default_value = tuple(self.outline_color)


def _on_light_change(self, context):
    engine.update_lite_sun_direction(
        azimuth_deg=self.sun_azimuth,
        elevation_deg=self.sun_elevation,
        soft_shadow=self.soft_ghibli_shadows,
    )


def _on_face_smooth_change(self, context):
    for obj in context.selected_objects:
        engine.update_face_normal_smoothness(obj, self.face_normal_smoothness)
    if context.active_object:
        engine.update_face_normal_smoothness(context.active_object, self.face_normal_smoothness)


class ToonForgeLiteProps(PropertyGroup):
    preset_style: EnumProperty(
        name="Style",
        items=presets.PRESET_ITEMS,
        default="CEL_ANIME",
    )
    use_outline: BoolProperty(name="Shadow-Free Outline", default=True)
    outline_thickness: FloatProperty(
        name="Outline Thickness",
        default=0.011,
        min=0.001,
        max=0.12,
        precision=4,
        update=_on_outline_change,
    )
    outline_color: FloatVectorProperty(
        name="Ink Color",
        subtype="COLOR",
        size=4,
        min=0.0,
        max=1.0,
        default=(0.10, 0.05, 0.16, 1.0),
        update=_on_outline_change,
    )
    # v1.1.0 Live Sun Dial & Anime Face Normal Smoother
    sun_azimuth: FloatProperty(
        name="Sun Angle",
        default=-42.0,
        min=-180.0,
        max=180.0,
        update=_on_light_change,
    )
    sun_elevation: FloatProperty(
        name="Sun Elevation",
        default=38.0,
        min=5.0,
        max=85.0,
        update=_on_light_change,
    )
    soft_ghibli_shadows: BoolProperty(
        name="Soft Ghibli Shadows",
        default=False,
        update=_on_light_change,
    )
    face_normal_smoothness: FloatProperty(
        name="Face Shadow Smoothness",
        default=0.85,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=_on_face_smooth_change,
    )
    status_text: StringProperty(name="Status", default="Ready")


class TOONFORGELITE_OT_apply(Operator):
    bl_idname = "toonforgelite.apply"
    bl_label = "Apply Toon Style"
    bl_description = "Non-destructively convert selected mesh(es) to Anime or Ghibli NPR (preserves textures)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.toonforge_lite
        pdata = presets.PRESETS[props.preset_style]
        objs = [o for o in context.selected_objects if o.type == "MESH"]
        if not objs and context.active_object and context.active_object.type == "MESH":
            objs = [context.active_object]
        if not objs:
            self.report({"WARNING"}, "Select at least one mesh object")
            return {"CANCELLED"}

        props.outline_color = pdata["outline_color"]
        props.outline_thickness = pdata["outline_thickness"]
        for obj in objs:
            if len(obj.data.materials) == 0:
                obj.data.materials.append(bpy.data.materials.new(f"{obj.name}_Toon"))
            for slot in obj.material_slots:
                if slot.material and slot.material.name != engine.OUTLINE_MAT_NAME:
                    engine.convert_material_to_toon(slot.material, pdata)
            if props.use_outline:
                engine.apply_outline(obj, thickness=props.outline_thickness, color=tuple(props.outline_color))

        props.status_text = f"Applied '{pdata['label']}' to {len(objs)} mesh(es)"
        self.report({"INFO"}, props.status_text)
        return {"FINISHED"}


class TOONFORGELITE_OT_revert(Operator):
    bl_idname = "toonforgelite.revert"
    bl_label = "Revert to Original PBR"
    bl_description = "Restore original Principled BSDF materials and remove outlines"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        objs = [o for o in context.selected_objects if o.type == "MESH"]
        if not objs and context.active_object and context.active_object.type == "MESH":
            objs = [context.active_object]
        reverted = 0
        for obj in objs:
            engine.remove_outline(obj)
            for slot in obj.material_slots:
                if slot.material and engine.revert_material_to_pbr(slot.material):
                    reverted += 1
        context.scene.toonforge_lite.status_text = f"Reverted {reverted} material(s) to PBR"
        return {"FINISHED"}


class TOONFORGELITE_OT_setup_scene(Operator):
    bl_idname = "toonforgelite.setup_scene"
    bl_label = "1-Click Anime Lights & Sky"
    bl_description = "Configure EEVEE, crisp NPR color management, 3/4 anime key sun & stylized sky"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.toonforge_lite
        engine.setup_npr_scene(context)
        engine.update_lite_sun_direction(
            azimuth_deg=props.sun_azimuth,
            elevation_deg=props.sun_elevation,
            soft_shadow=props.soft_ghibli_shadows,
        )
        props.status_text = "Anime Light Rig & Sky ready!"
        return {"FINISHED"}


class TOONFORGELITE_OT_fix_face_normals(Operator):
    bl_idname = "toonforgelite.fix_face_normals"
    bl_label = "1-Click Fix Anime Face Shadows"
    bl_description = "Smooth harsh nose/cheek cel shadows via automatic spherical Data Transfer normals"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.toonforge_lite
        objs = [o for o in context.selected_objects if o.type == "MESH"]
        if not objs and context.active_object and context.active_object.type == "MESH":
            objs = [context.active_object]
        if not objs:
            self.report({"WARNING"}, "Select a character head or mesh first")
            return {"CANCELLED"}
        for obj in objs:
            engine.apply_face_normal_fix(context, obj, smoothness=props.face_normal_smoothness)
        props.status_text = f"Smoothed anime face normals on {len(objs)} mesh(es)"
        return {"FINISHED"}


class TOONFORGELITE_OT_remove_face_normals(Operator):
    bl_idname = "toonforgelite.remove_face_normals"
    bl_label = "Remove Face Normal Fix"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        objs = [o for o in context.selected_objects if o.type == "MESH"]
        if not objs and context.active_object and context.active_object.type == "MESH":
            objs = [context.active_object]
        removed = sum(1 for o in objs if engine.remove_face_normal_fix(o))
        context.scene.toonforge_lite.status_text = f"Removed face normal fix from {removed} mesh(es)"
        return {"FINISHED"}


class TOONFORGELITE_OT_sync_shader(Operator):
    bl_idname = "toonforgelite.sync_shader"
    bl_label = "Sync Look to All Selected Mats"
    bl_description = "Copy active material cel shadow, brush & rim settings to all selected meshes (preserves each material's Base Color & textures)"
    bl_options = {"REGISTER", "UNDO"}

    SYNC_INPUTS = (
        "Shadow Tint",
        "Light Color Tint",
        "Shadow Threshold",
        "Shadow Softness",
        "Brush Strength",
        "Rim Strength",
    )

    def execute(self, context):
        act = context.active_object
        src_node = engine.find_lite_node(act.active_material) if (act and act.active_material) else None
        if src_node is None:
            self.report({"WARNING"}, "Active object has no ToonForge Lite material to copy from")
            return {"CANCELLED"}
        objs = [o for o in context.selected_objects if o.type == "MESH"]
        if not objs and act and act.type == "MESH":
            objs = [act]
        synced = 0
        seen = {act.active_material}
        for obj in objs:
            for slot in obj.material_slots:
                mat = slot.material
                if not mat or mat in seen:
                    continue
                seen.add(mat)
                dst_node = engine.find_lite_node(mat)
                if dst_node is None:
                    continue
                for sname in self.SYNC_INPUTS:
                    if sname in src_node.inputs and sname in dst_node.inputs:
                        val = src_node.inputs[sname].default_value
                        dst_node.inputs[sname].default_value = tuple(val) if hasattr(val, "__len__") else val
                synced += 1
        context.scene.toonforge_lite.status_text = f"Synced shader look to {synced} material(s)"
        return {"FINISHED"}


class TOONFORGELITE_PT_main(Panel):
    bl_label = "ToonForge Lite v2.0"
    bl_idname = "TOONFORGELITE_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ToonForge"

    def draw(self, context):
        layout = self.layout
        props = context.scene.toonforge_lite

        box = layout.box()
        box.label(text="1. Free NPR Styles", icon="SHADING_RENDERED")
        box.prop(props, "preset_style", text="")
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator("toonforgelite.apply", text="Apply to Selected", icon="BRUSH_DATA")
        box.operator("toonforgelite.revert", text="Revert to Original PBR", icon="LOOP_BACK")

        obj = context.active_object
        tf_node = engine.find_lite_node(obj.active_material) if (obj and obj.active_material) else None
        if tf_node is not None:
            sbox = layout.box()
            sbox.label(text="2. Live Shader Controls", icon="NODE_MATERIAL")
            col = sbox.column(align=True)
            col.prop(tf_node.inputs["Base Color"], "default_value", text="Base Color")
            if "Light Color Tint" in tf_node.inputs:
                col.prop(tf_node.inputs["Light Color Tint"], "default_value", text="Light Color Tint")
            col.prop(tf_node.inputs["Shadow Tint"], "default_value", text="Shadow Tint")
            col.prop(tf_node.inputs["Shadow Threshold"], "default_value", text="Threshold")
            col.prop(tf_node.inputs["Shadow Softness"], "default_value", text="Softness")
            col.prop(tf_node.inputs["Brush Strength"], "default_value", text="Painterly Brush")
            col.prop(tf_node.inputs["Rim Strength"], "default_value", text="Rim Light")
            sbox.separator()
            sbox.operator("toonforgelite.sync_shader", icon="LINKED")

        obox = layout.box()
        obox.label(text="3. Shadow-Free Outline", icon="MOD_SOLIDIFY")
        obox.prop(props, "use_outline")
        if props.use_outline:
            obox.prop(props, "outline_color")
            obox.prop(props, "outline_thickness")

        lbox = layout.box()
        lbox.label(text="4. Anime Lights & Face Normals", icon="LIGHT_SUN")
        lbox.operator("toonforgelite.setup_scene", icon="WORLD")
        if bpy.data.objects.get("TF_Lite_KeySun"):
            lcol = lbox.column(align=True)
            lcol.prop(props, "sun_azimuth")
            lcol.prop(props, "sun_elevation")
            lcol.prop(props, "soft_ghibli_shadows")
        lbox.separator()
        lbox.operator("toonforgelite.fix_face_normals", icon="MESH_UVSPHERE")
        if obj and obj.type == "MESH" and obj.modifiers.get(engine.FACE_NORMAL_MOD_NAME):
            lbox.prop(props, "face_normal_smoothness", slider=True)
            lbox.operator("toonforgelite.remove_face_normals", icon="X")

        if props.status_text:
            layout.label(text=props.status_text, icon="INFO")

        # Direct Lite-user exclusive 25% OFF Pro upgrade link (no nagware/popups)
        pbox = layout.box()
        pbox.label(text="Pro v2.0 Unlocks 10 Styles + Cel-Glass + GPv3:", icon="SOLO_ON")
        pbox.label(text="• Shinkai Cinema & Lo-Fi Night  • Anime Cel-Glass")
        pbox.label(text="• Spider-Verse Halftones        • Manga 45° Hatch")
        pbox.label(text="• 1-Click Convert/Revert Scene  • Arcane & OVA")
        prow = pbox.row()
        prow.scale_y = 1.25
        op = prow.operator("wm.url_open", text="Unlock Pro — $14.25 (25% OFF)", icon="URL")
        op.url = "https://polyforgeworks.gumroad.com/l/toonforge-pro/LITE2PRO25"

        # Clean Support & Feedback contact (email + GitHub issues)
        fbox = layout.box()
        fbox.label(text="Need Help or Feature Request?", icon="HELP")
        fbox.label(text="Email: codesummer369@gmail.com")
        frow = fbox.row(align=True)
        eop = frow.operator("wm.url_open", text="Email Support", icon="GREASEPENCIL")
        eop.url = "mailto:codesummer369@gmail.com?subject=ToonForge%20Lite%20Feedback"
        gop = frow.operator("wm.url_open", text="GitHub Issues", icon="URL")
        gop.url = "https://github.com/PolyForgeWorks/ToonForge-Lite/issues"


CLASSES = (
    ToonForgeLiteProps,
    TOONFORGELITE_OT_apply,
    TOONFORGELITE_OT_revert,
    TOONFORGELITE_OT_setup_scene,
    TOONFORGELITE_OT_fix_face_normals,
    TOONFORGELITE_OT_remove_face_normals,
    TOONFORGELITE_OT_sync_shader,
    TOONFORGELITE_PT_main,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.toonforge_lite = bpy.props.PointerProperty(type=ToonForgeLiteProps)


def unregister():
    if hasattr(bpy.types.Scene, "toonforge_lite"):
        del bpy.types.Scene.toonforge_lite
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
