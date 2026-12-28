# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "ToonForge Lite",
    "author": "PolyForgeWorks",
    "version": (1, 0, 2),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > ToonForge",
    "description": "Free 1-Click Anime & Ghibli Cel Shader + Shadow-Free Inverted-Hull Outlines for Blender 4.2 - 5.3+",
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
        engine.setup_npr_scene(context)
        context.scene.toonforge_lite.status_text = "Anime Light Rig & Sky ready!"
        return {"FINISHED"}


class TOONFORGELITE_PT_main(Panel):
    bl_label = "ToonForge Lite"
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
            col.prop(tf_node.inputs["Shadow Tint"], "default_value", text="Shadow Tint")
            col.prop(tf_node.inputs["Shadow Threshold"], "default_value", text="Threshold")
            col.prop(tf_node.inputs["Shadow Softness"], "default_value", text="Softness")
            col.prop(tf_node.inputs["Brush Strength"], "default_value", text="Painterly Brush")
            col.prop(tf_node.inputs["Rim Strength"], "default_value", text="Rim Light")

        obox = layout.box()
        obox.label(text="3. Shadow-Free Outline", icon="MOD_SOLIDIFY")
        obox.prop(props, "use_outline")
        if props.use_outline:
            obox.prop(props, "outline_color")
            obox.prop(props, "outline_thickness")

        lbox = layout.box()
        lbox.operator("toonforgelite.setup_scene", icon="WORLD")

        if props.status_text:
            layout.label(text=props.status_text, icon="INFO")

        # Direct Lite-user exclusive 25% OFF Pro upgrade link (no nagware/popups)
        pbox = layout.box()
        pbox.label(text="Pro Unlocks 4 More Styles + GPv3 Line Art:", icon="SOLO_ON")
        pbox.label(text="• Spider-Verse Halftones  • Manga 45° Hatch")
        pbox.label(text="• Arcane Hand-Painted     • Cyberpunk Neon")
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
