from __future__ import annotations

import bpy
from bpy.types import Menu, Operator, Panel


def draw_asset_form(layout, context, compact=False):
    settings = context.scene.tsg_asset_settings

    col = layout.column(align=True)
    col.label(text="Blender Asset Library", icon='ASSET_MANAGER')
    col.prop(settings, "library_name", text="")
    try:
        from .asset_utils import get_asset_library
        lib = get_asset_library(context, settings.library_name)
        if lib and lib.path:
            row = col.row()
            row.scale_y = 0.8
            row.label(text=bpy.path.abspath(lib.path), icon='FILE_FOLDER')
    except Exception:
        pass

    box = layout.box()
    box.label(text="Classification", icon='FILTER')
    box.prop(settings, "asset_type", text="Type")
    box.prop(settings, "set_name", text="Set / Folder")
    box.prop(settings, "catalog_path", text="Catalog")

    box = layout.box()
    row = box.row(align=True)
    row.prop(settings, "asset_name", text="Name")
    row.operator("tsg_assets.guess_asset_name", text="", icon='EYEDROPPER')
    box.prop(settings, "tags", text="Tags")

    row = layout.row(align=True)
    row.scale_y = 1.2
    row.operator("tsg_assets.add_asset", text="Add to Asset Library...", icon='ADD')
    if not compact:
        row.operator("wm.call_menu_pie", text="Pie", icon='MENU_PANEL').name = "TSGASSETS_MT_pie"


class TSGASSETS_OT_show_popup(Operator):
    bl_idname = "tsg_assets.show_popup"
    bl_label = "TSG Assets"
    bl_options = {'REGISTER'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=430)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        self.layout.label(text="TSG Assets", icon='ASSET_MANAGER')
        draw_asset_form(self.layout, context, compact=True)


class TSGASSETS_MT_pie(Menu):
    bl_label = "TSG Assets"
    bl_idname = "TSGASSETS_MT_pie"

    def draw(self, context):
        pie = self.layout.menu_pie()

        op = pie.operator("tsg_assets.choose_type", text="Object", icon='OBJECT_DATA')
        op.asset_type = 'OBJECT'

        op = pie.operator("tsg_assets.choose_type", text="Assembly", icon='OUTLINER_COLLECTION')
        op.asset_type = 'ASSEMBLY'

        op = pie.operator("tsg_assets.choose_type", text="Decal", icon='IMAGE_DATA')
        op.asset_type = 'DECAL'

        op = pie.operator("tsg_assets.choose_type", text="Material", icon='MATERIAL')
        op.asset_type = 'MATERIAL'

        pie.operator("tsg_assets.add_asset", text="Quick Add", icon='ADD')
        pie.operator("tsg_assets.show_popup", text="Asset Settings", icon='PREFERENCES')

        pie.separator()
        pie.separator()


class TSGASSETS_PT_root(Panel):
    bl_label = "TSG Assets"
    bl_idname = "TSGASSETS_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG Assets'

    def draw(self, context):
        row = self.layout.row(align=True)
        row.label(text="Asset workflow", icon='ASSET_MANAGER')
        row.operator("wm.call_menu_pie", text="", icon='MENU_PANEL').name = "TSGASSETS_MT_pie"
        row.operator("tsg_assets.show_popup", text="", icon='WINDOW')


class TSGASSETS_PT_add(Panel):
    bl_label = "Add to Library"
    bl_idname = "TSGASSETS_PT_add"
    bl_parent_id = "TSGASSETS_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG Assets'
    bl_options = set()

    def draw(self, context):
        draw_asset_form(self.layout, context)


class TSGASSETS_PT_filter_info(Panel):
    bl_label = "Library Filters"
    bl_idname = "TSGASSETS_PT_filter_info"
    bl_parent_id = "TSGASSETS_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG Assets'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.label(text="Two independent axes:", icon='FILTER')
        layout.label(text="Type: Object / Assembly / Decal / Material")
        layout.label(text="Set + Catalog: native Blender catalogs")
        layout.label(text="Visual browsing/search comes in the next stage.", icon='INFO')


CLASSES = (
    TSGASSETS_OT_show_popup,
    TSGASSETS_MT_pie,
    TSGASSETS_PT_root,
    TSGASSETS_PT_add,
    TSGASSETS_PT_filter_info,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
