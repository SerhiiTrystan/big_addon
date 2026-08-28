import bpy

from .operators import active_item


class TSGSCRIPT_UL_scripts(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        layout.label(text=item.name, icon='TEXT')


def draw_script_holder(layout, context, compact=False):
    scene = context.scene
    row = layout.row()
    row.template_list(
        'TSGSCRIPT_UL_scripts', '',
        scene, 'tsg_script_holder_items',
        scene, 'tsg_script_holder_index',
        rows=4 if compact else 6,
    )
    col = row.column(align=True)
    col.operator('tsg_script.add', text='', icon='ADD')
    col.operator('tsg_script.delete', text='', icon='REMOVE')
    col.separator()
    col.operator('tsg_script.reload', text='', icon='FILE_REFRESH')

    item = active_item(context)
    if item:
        box = layout.box()
        box.label(text=item.name, icon='TEXT')
        row = box.row(align=True)
        op = row.operator('tsg_script.run', text='Run', icon='PLAY')
        op.script_id = item.script_id
        op = row.operator('tsg_script.edit', text='Edit', icon='GREASEPENCIL')
        op.script_id = item.script_id
        row.operator('tsg_script.rename', text='Rename', icon='SORTALPHA')

    if not compact:
        layout.operator('tsg_script.open_folder', text='Open Scripts Folder', icon='FILE_FOLDER')


class TSGSCRIPT_OT_show_popup(bpy.types.Operator):
    bl_idname = 'tsg_script.show_popup'
    bl_label = 'TS Script Holder'

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=460)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        self.layout.label(text='TS Script Holder', icon='TEXT')
        draw_script_holder(self.layout, context, compact=True)


class TSGSCRIPT_PT_main(bpy.types.Panel):
    bl_label = 'TS Script Holder'
    bl_idname = 'TSGSCRIPT_PT_main'
    bl_parent_id = 'TSG_PT_root'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        draw_script_holder(self.layout, context)


class TSGSCRIPT_PT_text_editor(bpy.types.Panel):
    bl_label = 'TS Script Holder'
    bl_idname = 'TSGSCRIPT_PT_text_editor'
    bl_space_type = 'TEXT_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    @classmethod
    def poll(cls, context):
        text = getattr(context.space_data, 'text', None)
        return bool(text and text.get('tsg_script_holder_id'))

    def draw(self, context):
        layout = self.layout
        text = context.space_data.text
        layout.label(text=text.name, icon='TEXT')
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator('tsg_script.save', text='Save to Holder', icon='FILE_TICK')
        op = row.operator('tsg_script.run', text='Run', icon='PLAY')
        op.use_editor_text = True
        layout.operator('tsg_script.back_to_view3d', text='Back to 3D View', icon='VIEW3D')


CLASSES = (
    TSGSCRIPT_UL_scripts,
    TSGSCRIPT_OT_show_popup,
    TSGSCRIPT_PT_main,
    TSGSCRIPT_PT_text_editor,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
