from __future__ import annotations

import os
import traceback

import bpy
from bpy.app.handlers import persistent

from . import storage


TEXT_ID_PROP = "tsg_script_holder_id"


def reload_scripts(context):
    scene = context.scene
    old_id = None
    idx = getattr(scene, 'tsg_script_holder_index', 0)
    items = getattr(scene, 'tsg_script_holder_items', None)
    if items and 0 <= idx < len(items):
        old_id = items[idx].script_id

    scene.tsg_script_holder_items.clear()
    scripts = storage.load_data().get('scripts', [])
    scripts = sorted(scripts, key=lambda item: item.get('name', '').lower())
    new_index = 0
    for i, script in enumerate(scripts):
        item = scene.tsg_script_holder_items.add()
        item.script_id = script.get('id', '')
        item.name = script.get('name', 'Unnamed Script')
        if old_id and item.script_id == old_id:
            new_index = i

    scene.tsg_script_holder_index = min(new_index, max(0, len(scene.tsg_script_holder_items) - 1))


def active_item(context):
    items = context.scene.tsg_script_holder_items
    index = context.scene.tsg_script_holder_index
    if 0 <= index < len(items):
        return items[index]
    return None


def find_text_for_script(script_id):
    for text in bpy.data.texts:
        if text.get(TEXT_ID_PROP) == script_id:
            return text
    return None


def ensure_text(script_id, name):
    text = find_text_for_script(script_id)
    desired_name = f"TSG - {name}.py"
    if text is None:
        text = bpy.data.texts.new(desired_name)
    else:
        text.name = desired_name
    text.clear()
    text.write(storage.read_script(script_id))
    text[TEXT_ID_PROP] = script_id
    return text


def get_context_script_id(context):
    space = getattr(context, 'space_data', None)
    text = getattr(space, 'text', None)
    if text:
        return text.get(TEXT_ID_PROP, '')
    return ''


class TSGSCRIPT_OT_reload(bpy.types.Operator):
    bl_idname = "tsg_script.reload"
    bl_label = "Reload Scripts"

    def execute(self, context):
        reload_scripts(context)
        return {'FINISHED'}


class TSGSCRIPT_OT_add(bpy.types.Operator):
    bl_idname = "tsg_script.add"
    bl_label = "Add Script"

    name: bpy.props.StringProperty(name="Script Name", default="New Script")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=360)

    def execute(self, context):
        name = self.name.strip()
        if not name:
            self.report({'WARNING'}, "Script name cannot be empty")
            return {'CANCELLED'}
        script_id = storage.create_script(name)
        reload_scripts(context)
        for i, item in enumerate(context.scene.tsg_script_holder_items):
            if item.script_id == script_id:
                context.scene.tsg_script_holder_index = i
                break
        self.report({'INFO'}, f"Created script: {name}")
        return {'FINISHED'}


class TSGSCRIPT_OT_rename(bpy.types.Operator):
    bl_idname = "tsg_script.rename"
    bl_label = "Rename Script"

    name: bpy.props.StringProperty(name="Script Name")
    script_id: bpy.props.StringProperty(options={'HIDDEN'})

    def invoke(self, context, event):
        item = active_item(context)
        if not item:
            return {'CANCELLED'}
        self.script_id = item.script_id
        self.name = item.name
        return context.window_manager.invoke_props_dialog(self, width=360)

    def execute(self, context):
        name = self.name.strip()
        if not self.script_id or not name:
            return {'CANCELLED'}
        if not storage.rename_script(self.script_id, name):
            self.report({'WARNING'}, "Script not found")
            return {'CANCELLED'}
        text = find_text_for_script(self.script_id)
        if text:
            text.name = f"TSG - {name}.py"
        reload_scripts(context)
        self.report({'INFO'}, f"Renamed script to: {name}")
        return {'FINISHED'}


class TSGSCRIPT_OT_delete(bpy.types.Operator):
    bl_idname = "tsg_script.delete"
    bl_label = "Delete Script"

    script_id: bpy.props.StringProperty(options={'HIDDEN'})

    def invoke(self, context, event):
        item = active_item(context)
        if not item:
            return {'CANCELLED'}
        self.script_id = item.script_id
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        if not self.script_id:
            return {'CANCELLED'}
        text = find_text_for_script(self.script_id)
        if text:
            bpy.data.texts.remove(text)
        if not storage.delete_script(self.script_id):
            return {'CANCELLED'}
        reload_scripts(context)
        self.report({'INFO'}, "Script deleted")
        return {'FINISHED'}


class TSGSCRIPT_OT_edit(bpy.types.Operator):
    bl_idname = "tsg_script.edit"
    bl_label = "Edit Script"

    script_id: bpy.props.StringProperty(options={'HIDDEN'})

    def execute(self, context):
        item = None
        if self.script_id:
            for candidate in context.scene.tsg_script_holder_items:
                if candidate.script_id == self.script_id:
                    item = candidate
                    break
        else:
            item = active_item(context)
        if not item:
            return {'CANCELLED'}

        text = ensure_text(item.script_id, item.name)
        area = context.area
        if not area:
            self.report({'WARNING'}, "No editable Blender area available")
            return {'CANCELLED'}
        area.type = 'TEXT_EDITOR'
        area.spaces.active.text = text
        self.report({'INFO'}, "Edit the script, then use 'Save to Holder'")
        return {'FINISHED'}


class TSGSCRIPT_OT_save(bpy.types.Operator):
    bl_idname = "tsg_script.save"
    bl_label = "Save to Holder"

    def execute(self, context):
        script_id = get_context_script_id(context)
        text = getattr(context.space_data, 'text', None)
        if not script_id or not text:
            self.report({'WARNING'}, "This text is not a TSG Script Holder script")
            return {'CANCELLED'}
        if not storage.get_script(script_id):
            self.report({'WARNING'}, "Script record no longer exists")
            return {'CANCELLED'}
        storage.write_script(script_id, text.as_string())
        text.filepath = storage.script_filepath(script_id)
        self.report({'INFO'}, "Script saved to TSG Script Holder")
        return {'FINISHED'}


class TSGSCRIPT_OT_run(bpy.types.Operator):
    bl_idname = "tsg_script.run"
    bl_label = "Run Script"
    bl_options = {'REGISTER', 'UNDO'}

    script_id: bpy.props.StringProperty(options={'HIDDEN'})
    use_editor_text: bpy.props.BoolProperty(default=False, options={'HIDDEN'})

    def execute(self, context):
        script_id = self.script_id
        source = None
        filepath = None

        if self.use_editor_text:
            text = getattr(context.space_data, 'text', None)
            script_id = get_context_script_id(context)
            if text and script_id:
                source = text.as_string()
                filepath = storage.script_filepath(script_id)

        if not script_id:
            item = active_item(context)
            script_id = item.script_id if item else ''
        if not script_id:
            return {'CANCELLED'}

        script = storage.get_script(script_id)
        if not script:
            self.report({'WARNING'}, "Script not found")
            return {'CANCELLED'}
        filepath = filepath or storage.script_filepath(script_id)
        source = source if source is not None else storage.read_script(script_id)

        namespace = {
            '__name__': '__main__',
            '__file__': filepath,
            '__package__': None,
            'bpy': bpy,
        }
        try:
            exec(compile(source, filepath, 'exec'), namespace, namespace)
        except Exception as exc:
            traceback.print_exc()
            self.report({'ERROR'}, f"Script failed: {exc}. See System Console.")
            return {'CANCELLED'}

        self.report({'INFO'}, f"Ran script: {script.get('name', 'Script')}")
        return {'FINISHED'}


class TSGSCRIPT_OT_back_to_view3d(bpy.types.Operator):
    bl_idname = "tsg_script.back_to_view3d"
    bl_label = "Back to 3D View"

    def execute(self, context):
        if context.area:
            context.area.type = 'VIEW_3D'
        return {'FINISHED'}


class TSGSCRIPT_OT_open_folder(bpy.types.Operator):
    bl_idname = "tsg_script.open_folder"
    bl_label = "Open Scripts Folder"

    def execute(self, context):
        path = storage.get_storage_dir()
        try:
            bpy.ops.wm.path_open(filepath=path)
        except Exception:
            self.report({'INFO'}, path)
            print('TSG Script Holder:', path)
        return {'FINISHED'}


CLASSES = (
    TSGSCRIPT_OT_reload,
    TSGSCRIPT_OT_add,
    TSGSCRIPT_OT_rename,
    TSGSCRIPT_OT_delete,
    TSGSCRIPT_OT_edit,
    TSGSCRIPT_OT_save,
    TSGSCRIPT_OT_run,
    TSGSCRIPT_OT_back_to_view3d,
    TSGSCRIPT_OT_open_folder,
)


def _startup_reload():
    context = bpy.context
    if context and context.scene and hasattr(context.scene, 'tsg_script_holder_items'):
        try:
            reload_scripts(context)
            return None
        except Exception:
            return 0.5
    return 0.5


@persistent
def _reload_after_file_load(_dummy):
    # Scene properties are recreated when another .blend is opened. Reload the
    # global Script Holder index so the same library is immediately available.
    if not bpy.app.timers.is_registered(_startup_reload):
        bpy.app.timers.register(_startup_reload, first_interval=0.1)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if _reload_after_file_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_reload_after_file_load)
    if not bpy.app.timers.is_registered(_startup_reload):
        bpy.app.timers.register(_startup_reload, first_interval=0.2)


def unregister():
    if _reload_after_file_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_reload_after_file_load)
    if bpy.app.timers.is_registered(_startup_reload):
        bpy.app.timers.unregister(_startup_reload)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
