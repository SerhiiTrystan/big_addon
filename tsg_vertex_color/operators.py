import bpy
import time
from bpy.types import Operator
from . import storage


TOLERANCE = 1.0 / 255.0 + 1e-6


def _selected_mesh_objects(context):
    return [obj for obj in context.selected_objects if obj.type == 'MESH' and obj.data]


def _get_color_attribute(mesh, name):
    attrs = getattr(mesh, "color_attributes", None)
    if attrs is None:
        return None
    return attrs.get(name)


def _ensure_color_attribute(mesh, name):
    attrs = getattr(mesh, "color_attributes", None)
    if attrs is None:
        return None
    attr = attrs.get(name)
    if attr is None:
        # CORNER matches the common Vertex Paint / face-corner workflow and
        # stores a stable full-surface ID even when vertices are split by faces.
        attr = attrs.new(name=name, type='FLOAT_COLOR', domain='CORNER')
    return attr


def _fill_attribute(attr, color):
    rgba = tuple(float(v) for v in color)
    for item in attr.data:
        item.color = rgba


def _attribute_is_color(attr, target):
    if not attr or len(attr.data) == 0:
        return False
    target = tuple(float(v) for v in target)
    for item in attr.data:
        color = item.color
        if any(abs(float(color[i]) - target[i]) > TOLERANCE for i in range(4)):
            return False
    return True


def _sync_presets(context, select_id=None):
    scene = context.scene
    data = storage.load_data()
    if select_id is None:
        select_id = data.get('active_id', '')
    scene.tsg_vcol_presets.clear()
    active_index = -1
    for i, src in enumerate(data.get('presets', [])):
        item = scene.tsg_vcol_presets.add()
        item.preset_id = src['id']
        item.name = src['name']
        item.color = tuple(src['color'])
        if src['id'] == select_id:
            active_index = i
    if active_index < 0 and len(scene.tsg_vcol_presets):
        active_index = 0
    scene.tsg_vcol_preset_index = active_index
    if active_index >= 0:
        scene.tsg_vcol_color = tuple(scene.tsg_vcol_presets[active_index].color)
        storage.set_active(scene.tsg_vcol_presets[active_index].preset_id)


def _active_preset(scene):
    idx = scene.tsg_vcol_preset_index
    if 0 <= idx < len(scene.tsg_vcol_presets):
        return scene.tsg_vcol_presets[idx]
    return None


class TSGVCOL_OT_refresh_presets(Operator):
    bl_idname = "tsg_vcol.refresh_presets"
    bl_label = "Refresh ID Colors"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        _sync_presets(context)
        return {'FINISHED'}


class TSGVCOL_OT_add_preset(Operator):
    bl_idname = "tsg_vcol.add_preset"
    bl_label = "Add ID Color"
    bl_description = "Save the current color as a reusable ID color preset"
    bl_options = {'REGISTER'}

    name: bpy.props.StringProperty(name="Name", default="ID Color")

    def invoke(self, context, event):
        self.name = f"ID Color {len(storage.load_data().get('presets', [])) + 1}"
        return context.window_manager.invoke_props_dialog(self, width=300)

    def execute(self, context):
        preset_id = storage.create_preset(self.name, context.scene.tsg_vcol_color)
        _sync_presets(context, preset_id)
        return {'FINISHED'}


class TSGVCOL_OT_delete_preset(Operator):
    bl_idname = "tsg_vcol.delete_preset"
    bl_label = "Delete ID Color"
    bl_description = "Delete the selected saved ID color preset"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _active_preset(context.scene) is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        item = _active_preset(context.scene)
        if not item:
            return {'CANCELLED'}
        storage.delete_preset(item.preset_id)
        _sync_presets(context)
        return {'FINISHED'}


class TSGVCOL_OT_rename_preset(Operator):
    bl_idname = "tsg_vcol.rename_preset"
    bl_label = "Rename ID Color"
    bl_description = "Rename the selected ID color preset"
    bl_options = {'REGISTER'}

    index: bpy.props.IntProperty(default=-1)
    name: bpy.props.StringProperty(name="Name")

    def invoke(self, context, event):
        idx = self.index if self.index >= 0 else context.scene.tsg_vcol_preset_index
        if not (0 <= idx < len(context.scene.tsg_vcol_presets)):
            return {'CANCELLED'}
        self.index = idx
        self.name = context.scene.tsg_vcol_presets[idx].name
        return context.window_manager.invoke_props_dialog(self, width=300)

    def execute(self, context):
        if not (0 <= self.index < len(context.scene.tsg_vcol_presets)):
            return {'CANCELLED'}
        item = context.scene.tsg_vcol_presets[self.index]
        storage.rename_preset(item.preset_id, self.name)
        _sync_presets(context, item.preset_id)
        return {'FINISHED'}


class TSGVCOL_OT_activate_preset(Operator):
    bl_idname = "tsg_vcol.activate_preset"
    bl_label = "Select ID Color"
    bl_description = "Select this saved ID color; double-click to rename"
    bl_options = {'INTERNAL'}

    index: bpy.props.IntProperty(default=-1)
    _last_index = -1
    _last_time = 0.0

    def invoke(self, context, event):
        if not (0 <= self.index < len(context.scene.tsg_vcol_presets)):
            return {'CANCELLED'}
        now = time.monotonic()
        is_double = self.__class__._last_index == self.index and (now - self.__class__._last_time) <= 0.38
        self.__class__._last_index = self.index
        self.__class__._last_time = now

        context.scene.tsg_vcol_preset_index = self.index
        item = context.scene.tsg_vcol_presets[self.index]
        context.scene.tsg_vcol_color = tuple(item.color)
        storage.set_active(item.preset_id)

        if is_double:
            bpy.ops.tsg_vcol.rename_preset('INVOKE_DEFAULT', index=self.index)
        return {'FINISHED'}


class TSGVCOL_OT_update_preset_color(Operator):
    bl_idname = "tsg_vcol.update_preset_color"
    bl_label = "Update Saved Color"
    bl_description = "Replace the selected preset color with the current color"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _active_preset(context.scene) is not None

    def execute(self, context):
        item = _active_preset(context.scene)
        storage.update_preset_color(item.preset_id, context.scene.tsg_vcol_color)
        _sync_presets(context, item.preset_id)
        return {'FINISHED'}


class TSGVCOL_OT_add_named_attribute(Operator):
    bl_idname = "tsg_vcol.add_named_attribute"
    bl_label = "Add Vertex Color Attribute"
    bl_description = "Create the chosen color attribute on all selected mesh objects and make it active"
    bl_options = {'REGISTER', 'UNDO'}

    attribute_name: bpy.props.StringProperty(name="Attribute Name", default="colorSet1")

    @classmethod
    def poll(cls, context):
        return bool(_selected_mesh_objects(context))

    def execute(self, context):
        name = self.attribute_name.strip()
        if not name:
            self.report({'WARNING'}, "Attribute name is empty")
            return {'CANCELLED'}

        processed_meshes = set()
        created = 0
        existing = 0
        for obj in _selected_mesh_objects(context):
            mesh = obj.data
            key = mesh.as_pointer()
            if key in processed_meshes:
                continue
            processed_meshes.add(key)

            attr = _get_color_attribute(mesh, name)
            if attr is None:
                attr = _ensure_color_attribute(mesh, name)
                if attr is None:
                    continue
                created += 1
            else:
                existing += 1

            try:
                mesh.color_attributes.active_color = attr
            except Exception:
                try:
                    mesh.color_attributes.active = attr
                except Exception:
                    pass
            mesh.update()

        context.scene.tsg_vcol_layer_name = name

        if not created and not existing:
            self.report({'WARNING'}, "No mesh color attributes could be created")
            return {'CANCELLED'}

        self.report({'INFO'}, f"{name}: created {created}, already existed {existing}")
        return {'FINISHED'}


class TSGVCOL_OT_fill(Operator):
    bl_idname = "tsg_vcol.fill"
    bl_label = "Fill ID Color"
    bl_description = "Fill the entire selected mesh object(s) with the chosen vertex color"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(_selected_mesh_objects(context))

    def execute(self, context):
        scene = context.scene
        name = scene.tsg_vcol_layer_name.strip() or "ID_Map"
        color = scene.tsg_vcol_color
        objects = _selected_mesh_objects(context)

        processed_meshes = set()
        filled = 0
        for obj in objects:
            mesh = obj.data
            key = mesh.as_pointer()
            if key in processed_meshes:
                continue
            processed_meshes.add(key)
            attr = _ensure_color_attribute(mesh, name)
            if not attr:
                continue
            _fill_attribute(attr, color)
            try:
                mesh.color_attributes.active_color = attr
            except Exception:
                try:
                    mesh.color_attributes.active = attr
                except Exception:
                    pass
            mesh.update()
            filled += 1

        if not filled:
            self.report({'WARNING'}, "No mesh color attributes could be written")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Filled {filled} mesh data-block(s) with {name}")
        return {'FINISHED'}


class TSGVCOL_OT_select_objects(Operator):
    bl_idname = "tsg_vcol.select_objects"
    bl_label = "Select Objects by ID Color"
    bl_description = "Select mesh objects whose full ID color attribute matches the chosen color"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.mode != 'OBJECT':
            try:
                bpy.ops.object.mode_set(mode='OBJECT')
            except Exception:
                self.report({'WARNING'}, "Switch to Object Mode to select objects")
                return {'CANCELLED'}

        scene = context.scene
        name = scene.tsg_vcol_layer_name.strip() or "ID_Map"
        target = scene.tsg_vcol_color

        for obj in context.view_layer.objects:
            try:
                obj.select_set(False)
            except Exception:
                pass

        matches = []
        for obj in context.view_layer.objects:
            if obj.type != 'MESH' or not obj.data:
                continue
            attr = _get_color_attribute(obj.data, name)
            if _attribute_is_color(attr, target):
                try:
                    obj.select_set(True)
                    matches.append(obj)
                except Exception:
                    pass

        if matches:
            context.view_layer.objects.active = matches[0]
            self.report({'INFO'}, f"Selected {len(matches)} object(s)")
        else:
            self.report({'INFO'}, "No objects use the selected ID color")
        return {'FINISHED'}


class TSGVCOL_OT_delete(Operator):
    bl_idname = "tsg_vcol.delete"
    bl_label = "Delete Vertex Color"
    bl_description = "Delete the configured color attribute from all selected mesh objects"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(_selected_mesh_objects(context))

    def execute(self, context):
        name = context.scene.tsg_vcol_layer_name.strip() or "ID_Map"
        processed_meshes = set()
        removed = 0
        for obj in _selected_mesh_objects(context):
            mesh = obj.data
            key = mesh.as_pointer()
            if key in processed_meshes:
                continue
            processed_meshes.add(key)
            attr = _get_color_attribute(mesh, name)
            if attr is not None:
                mesh.color_attributes.remove(attr)
                mesh.update()
                removed += 1

        if removed:
            self.report({'INFO'}, f"Removed {name} from {removed} mesh data-block(s)")
        else:
            self.report({'INFO'}, f"No {name} color attribute found on selection")
        return {'FINISHED'}


class TSGVCOL_OT_pick_from_active(Operator):
    bl_idname = "tsg_vcol.pick_from_active"
    bl_label = "Pick ID Color"
    bl_description = "Read the uniform ID color from the active object's configured color attribute"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'MESH'

    def execute(self, context):
        obj = context.active_object
        name = context.scene.tsg_vcol_layer_name.strip() or "ID_Map"
        attr = _get_color_attribute(obj.data, name)
        if not attr or len(attr.data) == 0:
            self.report({'WARNING'}, f"Active object has no {name} color attribute")
            return {'CANCELLED'}
        context.scene.tsg_vcol_color = tuple(attr.data[0].color)
        return {'FINISHED'}


CLASSES = (
    TSGVCOL_OT_refresh_presets,
    TSGVCOL_OT_add_preset,
    TSGVCOL_OT_delete_preset,
    TSGVCOL_OT_rename_preset,
    TSGVCOL_OT_activate_preset,
    TSGVCOL_OT_update_preset_color,
    TSGVCOL_OT_add_named_attribute,
    TSGVCOL_OT_fill,
    TSGVCOL_OT_select_objects,
    TSGVCOL_OT_delete,
    TSGVCOL_OT_pick_from_active,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
