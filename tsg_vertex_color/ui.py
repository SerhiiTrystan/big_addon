import bpy
from bpy.types import Operator, Panel
from .operators import _sync_presets


def _ensure_ui_presets(context):
    scene = context.scene
    if len(scene.tsg_vcol_presets) == 0:
        data_path_exists = True
        try:
            from . import storage
            data = storage.load_data()
            if data.get('presets'):
                _sync_presets(context)
        except Exception:
            pass


def draw_preset_list(layout, context):
    scene = context.scene
    _ensure_ui_presets(context)

    box = layout.box()
    header = box.row(align=True)
    header.label(text="Saved ID Colors", icon='COLOR')
    header.operator("tsg_vcol.add_preset", text="", icon='ADD')
    sub = header.row(align=True)
    sub.enabled = 0 <= scene.tsg_vcol_preset_index < len(scene.tsg_vcol_presets)
    sub.operator("tsg_vcol.delete_preset", text="", icon='REMOVE')

    if not scene.tsg_vcol_presets:
        col = box.column(align=True)
        col.label(text="No saved colors yet", icon='INFO')
        col.label(text="Choose a color and press +")
        return

    for i, item in enumerate(scene.tsg_vcol_presets):
        row = box.row(align=True)
        active = i == scene.tsg_vcol_preset_index
        marker = row.row(align=True)
        marker.scale_x = 0.55
        marker.prop(item, "color", text="")
        op = row.operator(
            "tsg_vcol.activate_preset",
            text=item.name,
            depress=active,
            icon='CHECKMARK' if active else 'BLANK1',
        )
        op.index = i

    hint = box.row()
    hint.scale_y = 0.75
    hint.label(text="Double-click a name to rename", icon='MOUSE_LMB')


def draw_tools(layout, context, popup=False):
    scene = context.scene

    draw_preset_list(layout, context)

    box = layout.box()
    box.label(text="Working Color", icon='COLOR')
    row = box.row(align=True)
    row.prop(scene, "tsg_vcol_color", text="")
    row.operator("tsg_vcol.pick_from_active", text="", icon='EYEDROPPER')
    if 0 <= scene.tsg_vcol_preset_index < len(scene.tsg_vcol_presets):
        box.operator("tsg_vcol.update_preset_color", text="Update Saved Color", icon='FILE_REFRESH')
    box.prop(scene, "tsg_vcol_layer_name", text="Attribute")

    attrs_box = layout.box()
    attrs_box.label(text="Quick Color Attributes", icon='GROUP_VCOL')
    row = attrs_box.row(align=True)
    op = row.operator("tsg_vcol.add_named_attribute", text="colorSet1")
    op.attribute_name = "colorSet1"
    op = row.operator("tsg_vcol.add_named_attribute", text="decal")
    op.attribute_name = "decal"
    row = attrs_box.row(align=True)
    op = row.operator("tsg_vcol.add_named_attribute", text="ao")
    op.attribute_name = "ao"
    op = row.operator("tsg_vcol.add_named_attribute", text="decal2")
    op.attribute_name = "decal2"

    row = layout.row(align=True)
    row.scale_y = 1.35
    row.operator("tsg_vcol.fill", text="Add / Fill Selected", icon='BRUSH_DATA')

    row = layout.row(align=True)
    row.operator("tsg_vcol.select_objects", text="Select Objects", icon='RESTRICT_SELECT_OFF')
    sub = row.row(align=True)
    sub.alert = True
    sub.operator("tsg_vcol.delete", text="Delete Color", icon='TRASH')

    if popup:
        layout.separator()
        layout.label(text="Saved colors work like reusable ID groups", icon='INFO')


class TSGVCOL_OT_show_popup(Operator):
    bl_idname = "tsg_vcol.show_popup"
    bl_label = "TSG Vertex Color Popup"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def invoke(self, context, event):
        _sync_presets(context)
        return context.window_manager.invoke_popup(self, width=390)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        self.layout.label(text="TSG Vertex Color", icon='VPAINT_HLT')
        draw_tools(self.layout, context, popup=True)


class TSGVCOL_PT_root(Panel):
    bl_label = "TSG Vertex Color"
    bl_idname = "TSGVCOL_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG Vertex Color'

    def draw(self, context):
        row = self.layout.row(align=True)
        row.label(text="ID Map workflow", icon='VPAINT_HLT')
        row.operator("tsg_vcol.show_popup", text="", icon='WINDOW')
        draw_tools(self.layout, context, popup=False)


CLASSES = (TSGVCOL_OT_show_popup,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
