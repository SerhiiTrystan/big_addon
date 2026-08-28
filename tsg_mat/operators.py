import os
import uuid

import bpy
import bmesh
from bpy.props import BoolProperty, StringProperty
from bpy.types import Operator

from .utils import (
    UUID_KEY, get_material_uuid, ensure_material_uuid, get_material_tag, set_material_tag,
    load_cache, save_cache, preview_filepath, selected_names, set_selected_names,
    redraw_view3d, material_is_supported,
)
from .preview import render_previews, reset_preview_collection

class TSGMAT_OT_add_tag(Operator):
    bl_idname = "tsg_mat.add_tag"
    bl_label = "Add Material Tag"
    bl_options = {'REGISTER', 'UNDO'}

    tag_name: StringProperty(name="Tag", default="New Tag")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        self.layout.prop(self, "tag_name")

    def execute(self, context):
        tag = self.tag_name.strip()
        if not tag or tag.startswith("__"):
            self.report({'ERROR'}, "Invalid tag name")
            return {'CANCELLED'}
        cache = load_cache()
        if tag not in cache["tags"]:
            cache["tags"].append(tag)
            cache["tags"] = sorted(set(cache["tags"]), key=str.lower)
            save_cache(cache)
        context.scene.tsg_mat_active_tag = tag
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_remove_tag(Operator):
    bl_idname = "tsg_mat.remove_tag"
    bl_label = "Remove Active Tag"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene.tsg_mat_active_tag not in {"", "__ALL__", "__UNTAGGED__"}

    def execute(self, context):
        tag = context.scene.tsg_mat_active_tag
        for mat in bpy.data.materials:
            if get_material_tag(mat) == tag:
                set_material_tag(mat, "")
        cache = load_cache()
        cache["tags"] = [t for t in cache["tags"] if t != tag]
        save_cache(cache)
        context.scene.tsg_mat_active_tag = "__ALL__"
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_filter_tag(Operator):
    bl_idname = "tsg_mat.filter_tag"
    bl_label = "Filter by Tag"

    tag_name: StringProperty()

    def execute(self, context):
        context.scene.tsg_mat_active_tag = self.tag_name
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_filter_menu(Operator):
    bl_idname = "tsg_mat.filter_menu"
    bl_label = "All Material Tags"

    def invoke(self, context, event):
        context.window_manager.popup_menu(self.draw_menu, title="Filter Tags", icon='FILTER')
        return {'FINISHED'}

    def draw_menu(self, menu, context):
        layout = menu.layout
        active = context.scene.tsg_mat_active_tag
        for tag_name, label in (("__ALL__", "All"), ("__UNTAGGED__", "Untagged")):
            op = layout.operator("tsg_mat.filter_tag", text=label,
                                 icon='CHECKMARK' if active == tag_name else 'TAG')
            op.tag_name = tag_name
        layout.separator()
        for tag in load_cache()["tags"]:
            op = layout.operator("tsg_mat.filter_tag", text=tag,
                                 icon='CHECKMARK' if active == tag else 'TAG')
            op.tag_name = tag


class TSGMAT_OT_assign_tag(Operator):
    bl_idname = "tsg_mat.assign_tag"
    bl_label = "Assign Tag"
    bl_options = {'REGISTER', 'UNDO'}

    tag_name: StringProperty()
    material_name: StringProperty()

    def execute(self, context):
        targets = []
        if self.material_name:
            mat = bpy.data.materials.get(self.material_name)
            if mat:
                targets.append(mat)
        else:
            targets = [bpy.data.materials.get(n) for n in selected_names(context.scene)]
            targets = [m for m in targets if m]
        if not targets:
            self.report({'WARNING'}, "No material selected")
            return {'CANCELLED'}
        changed = 0
        for mat in targets:
            if set_material_tag(mat, self.tag_name):
                changed += 1
        self.report({'INFO'}, f"Tagged {changed} material(s)")
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_clear_tag(Operator):
    bl_idname = "tsg_mat.clear_tag"
    bl_label = "Clear Tag"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty()

    def execute(self, context):
        mat = bpy.data.materials.get(self.material_name)
        if not mat:
            return {'CANCELLED'}
        if not set_material_tag(mat, ""):
            self.report({'WARNING'}, "Linked material cannot be edited")
            return {'CANCELLED'}
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_tag_menu(Operator):
    bl_idname = "tsg_mat.tag_menu"
    bl_label = "Material Tag"

    material_name: StringProperty()

    def invoke(self, context, event):
        context.window_manager.popup_menu(self.draw_menu, title="Tag", icon='TAG')
        return {'FINISHED'}

    def draw_menu(self, menu, context):
        layout = menu.layout
        mat = bpy.data.materials.get(self.material_name)
        current = get_material_tag(mat) if mat else ""
        op = layout.operator("tsg_mat.clear_tag", text="No Tag", icon='X')
        op.material_name = self.material_name
        for tag in load_cache()["tags"]:
            op = layout.operator("tsg_mat.assign_tag", text=tag,
                                 icon='CHECKMARK' if current == tag else 'TAG')
            op.material_name = self.material_name
            op.tag_name = tag


# -----------------------------------------------------------------------------
# Selection / assignment / editing
# -----------------------------------------------------------------------------


class TSGMAT_OT_toggle_select(Operator):
    bl_idname = "tsg_mat.toggle_select"
    bl_label = "Select Material"

    material_name: StringProperty()

    def execute(self, context):
        names = selected_names(context.scene)
        if self.material_name in names:
            names.remove(self.material_name)
        else:
            names.add(self.material_name)
        set_selected_names(context.scene, names)
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_clear_selection(Operator):
    bl_idname = "tsg_mat.clear_selection"
    bl_label = "Clear Material Selection"

    def execute(self, context):
        context.scene.tsg_mat_selected.clear()
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_pick(Operator):
    bl_idname = "tsg_mat.pick"
    bl_label = "Pick Materials from Selection"

    def execute(self, context):
        names = set()
        if context.mode == 'EDIT_MESH':
            for obj in context.objects_in_mode_unique_data:
                if obj.type != 'MESH':
                    continue
                for poly in obj.data.polygons:
                    if poly.select and poly.material_index < len(obj.material_slots):
                        mat = obj.material_slots[poly.material_index].material
                        if mat:
                            names.add(mat.name)
        else:
            for obj in context.selected_objects:
                if obj.type != 'MESH':
                    continue
                for slot in obj.material_slots:
                    if slot.material:
                        names.add(slot.material.name)
        set_selected_names(context.scene, names)
        self.report({'INFO'}, f"Picked {len(names)} material(s)")
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_assign(Operator):
    bl_idname = "tsg_mat.assign"
    bl_label = "Assign Material"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty()

    def _target(self, context):
        if self.material_name:
            return bpy.data.materials.get(self.material_name)
        names = list(selected_names(context.scene))
        return bpy.data.materials.get(names[0]) if len(names) == 1 else None

    def execute(self, context):
        mat = self._target(context)
        if not mat:
            self.report({'ERROR'}, "Select exactly one material")
            return {'CANCELLED'}
        objects = context.objects_in_mode_unique_data if context.mode == 'EDIT_MESH' else context.selected_objects
        mesh_objects = [obj for obj in objects if obj and obj.type == 'MESH']
        if not mesh_objects:
            self.report({'ERROR'}, "Select a mesh object")
            return {'CANCELLED'}

        if context.mode == 'EDIT_MESH':
            # Work through BMesh so assignment is reliable while Blender is in Edit Mode.
            # If the mesh had no material slots at all, assign the new material to the
            # whole mesh. Otherwise only selected faces receive it.
            for obj in mesh_objects:
                bm = bmesh.from_edit_mesh(obj.data)
                had_slots = len(obj.data.materials) > 0
                slot_index = next((i for i, slot in enumerate(obj.material_slots) if slot.material == mat), -1)
                if slot_index < 0:
                    obj.data.materials.append(mat)
                    slot_index = len(obj.data.materials) - 1

                faces = bm.faces if not had_slots else (face for face in bm.faces if face.select)
                changed = False
                for face in faces:
                    face.material_index = slot_index
                    changed = True
                if changed:
                    bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
        else:
            # Safe object-mode behavior: use active slot, or create one.
            for obj in mesh_objects:
                if not obj.material_slots:
                    obj.data.materials.append(mat)
                else:
                    idx = max(0, min(obj.active_material_index, len(obj.material_slots) - 1))
                    obj.material_slots[idx].material = mat
        self.report({'INFO'}, f"Assigned {mat.name}")
        return {'FINISHED'}


class TSGMAT_OT_clear_materials(Operator):
    bl_idname = "tsg_mat.clear_materials"
    bl_label = "Clear Materials"
    bl_description = "Remove all material slots from selected mesh objects"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        objects = context.objects_in_mode_unique_data if context.mode == 'EDIT_MESH' else context.selected_objects
        mesh_objects = [obj for obj in objects if obj and obj.type == 'MESH']
        if not mesh_objects:
            self.report({'WARNING'}, "Select at least one mesh object")
            return {'CANCELLED'}

        cleared = 0
        for obj in mesh_objects:
            if not obj.data.materials:
                continue
            if context.mode == 'EDIT_MESH':
                bm = bmesh.from_edit_mesh(obj.data)
                for face in bm.faces:
                    face.material_index = 0
            obj.data.materials.clear()
            if context.mode == 'EDIT_MESH':
                bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
            cleared += 1

        self.report({'INFO'}, f"Cleared materials from {cleared} object(s)")
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_quick_assign(Operator):
    bl_idname = "tsg_mat.quick_assign"
    bl_label = "Quick Assign Material"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty()

    def execute(self, context):
        result = bpy.ops.tsg_mat.assign(material_name=self.material_name)
        return result if isinstance(result, set) else {'FINISHED'}


class TSGMAT_OT_select_objects(Operator):
    bl_idname = "tsg_mat.select_objects"
    bl_label = "Select Objects Using Materials"
    bl_description = "Select all scene objects that use the material(s) currently selected in TSG Mat"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        names = selected_names(context.scene)
        if not names:
            self.report({'WARNING'}, "No materials selected")
            return {'CANCELLED'}
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT')
        count = 0
        first = None
        for obj in context.scene.objects:
            if obj.type == 'MESH' and any(slot.material and slot.material.name in names for slot in obj.material_slots):
                obj.select_set(True)
                if first is None:
                    first = obj
                count += 1
        if first is not None:
            context.view_layer.objects.active = first
        redraw_view3d()
        material_label = next(iter(names)) if len(names) == 1 else f"{len(names)} materials"
        self.report({'INFO'}, f"Selected {count} object(s) using {material_label}")
        return {'FINISHED'}


class TSGMAT_OT_create(Operator):
    bl_idname = "tsg_mat.create"
    bl_label = "New Material"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty(name="Name", default="Material")
    assign: BoolProperty(name="Assign to Selection", default=True)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        self.layout.prop(self, "material_name")
        self.layout.prop(self, "assign")

    def execute(self, context):
        mat = bpy.data.materials.new(self.material_name.strip() or "Material")
        mat.use_nodes = True
        ensure_material_uuid(mat)
        set_selected_names(context.scene, {mat.name})
        if self.assign:
            bpy.ops.tsg_mat.assign(material_name=mat.name)
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_duplicate(Operator):
    bl_idname = "tsg_mat.duplicate"
    bl_label = "Duplicate Material"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty()

    def execute(self, context):
        mat = bpy.data.materials.get(self.material_name)
        if not mat:
            return {'CANCELLED'}
        copy = mat.copy()
        copy.name = mat.name + " Copy"
        copy[UUID_KEY] = str(uuid.uuid4())
        set_selected_names(context.scene, {copy.name})
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_rename(Operator):
    bl_idname = "tsg_mat.rename"
    bl_label = "Rename Material"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty()
    new_name: StringProperty(name="Name")

    def invoke(self, context, event):
        mat = bpy.data.materials.get(self.material_name)
        if not mat:
            return {'CANCELLED'}
        self.new_name = mat.name
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        self.layout.prop(self, "new_name")

    def execute(self, context):
        mat = bpy.data.materials.get(self.material_name)
        if not mat or mat.library:
            self.report({'ERROR'}, "Material cannot be renamed")
            return {'CANCELLED'}
        old = mat.name
        mat.name = self.new_name.strip() or old
        names = selected_names(context.scene)
        if old in names:
            names.remove(old)
            names.add(mat.name)
            set_selected_names(context.scene, names)
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_delete(Operator):
    bl_idname = "tsg_mat.delete"
    bl_label = "Delete Material"
    bl_options = {'REGISTER', 'UNDO'}

    material_name: StringProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        mat = bpy.data.materials.get(self.material_name)
        if not mat or mat.library:
            self.report({'ERROR'}, "Linked material cannot be deleted")
            return {'CANCELLED'}
        uid = get_material_uuid(mat)
        path = preview_filepath(mat)
        bpy.data.materials.remove(mat, do_unlink=True)
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass
        cache = load_cache()
        cache["materials"].pop(uid, None)
        save_cache(cache)
        set_selected_names(context.scene, selected_names(context.scene))
        reset_preview_collection()
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_edit_shader(Operator):
    bl_idname = "tsg_mat.edit_shader"
    bl_label = "Edit in Shader Editor"

    material_name: StringProperty()

    def execute(self, context):
        mat = bpy.data.materials.get(self.material_name)
        if not mat:
            return {'CANCELLED'}
        obj = context.active_object
        if obj and obj.type == 'MESH':
            obj.active_material = mat
        target_area = None
        for area in context.screen.areas if context.screen else []:
            if area.type == 'NODE_EDITOR':
                target_area = area
                break
        if target_area is None and context.area:
            target_area = context.area
            target_area.type = 'NODE_EDITOR'
        if target_area and target_area.type == 'NODE_EDITOR':
            space = target_area.spaces.active
            space.tree_type = 'ShaderNodeTree'
            try:
                space.shader_type = 'OBJECT'
            except Exception:
                pass
        return {'FINISHED'}


class TSGMAT_OT_select_unused(Operator):
    bl_idname = "tsg_mat.select_unused"
    bl_label = "Select Unused Materials"

    def execute(self, context):
        names = {mat.name for mat in bpy.data.materials
                 if material_is_supported(mat) and mat.users == 0 and not mat.use_fake_user and not mat.library}
        set_selected_names(context.scene, names)
        self.report({'INFO'}, f"Selected {len(names)} unused material(s)")
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_delete_selected_unused(Operator):
    bl_idname = "tsg_mat.delete_selected_unused"
    bl_label = "Delete Selected Unused"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        names = list(selected_names(context.scene))
        deleted = 0
        for name in names:
            mat = bpy.data.materials.get(name)
            # Protected: linked, fake-user, actually used, or tagged materials.
            if not mat or mat.library or mat.users != 0 or mat.use_fake_user or get_material_tag(mat):
                continue
            uid = get_material_uuid(mat)
            path = preview_filepath(mat)
            bpy.data.materials.remove(mat, do_unlink=True)
            try:
                if os.path.isfile(path):
                    os.remove(path)
            except OSError:
                pass
            cache = load_cache()
            cache["materials"].pop(uid, None)
            save_cache(cache)
            deleted += 1
        context.scene.tsg_mat_selected.clear()
        reset_preview_collection()
        self.report({'INFO'}, f"Deleted {deleted} untagged unused material(s)")
        redraw_view3d()
        return {'FINISHED'}


class TSGMAT_OT_card_menu(Operator):
    bl_idname = "tsg_mat.card_menu"
    bl_label = "Material Actions"

    material_name: StringProperty()

    def invoke(self, context, event):
        context.window_manager.popup_menu(self.draw_menu, title=self.material_name, icon='MATERIAL')
        return {'FINISHED'}

    def draw_menu(self, menu, context):
        layout = menu.layout
        for op_id, text, icon in (
            ("tsg_mat.assign", "Assign", 'CHECKMARK'),
            ("tsg_mat.edit_shader", "Edit Shader", 'NODE_MATERIAL'),
            ("tsg_mat.duplicate", "Duplicate", 'DUPLICATE'),
            ("tsg_mat.rename", "Rename", 'GREASEPENCIL'),
            ("tsg_mat.tag_menu", "Tag", 'TAG'),
            ("tsg_mat.delete", "Delete", 'TRASH'),
        ):
            op = layout.operator(op_id, text=text, icon=icon)
            op.material_name = self.material_name


# -----------------------------------------------------------------------------
# Preview operators / popup
# -----------------------------------------------------------------------------


class TSGMAT_OT_update_previews(Operator):
    bl_idname = "tsg_mat.update_previews"
    bl_label = "Update Changed Previews"
    bl_description = "Render missing or changed material previews with Cycles"

    force_all: BoolProperty(default=False)

    def execute(self, context):
        mats = [m for m in bpy.data.materials if material_is_supported(m)]
        try:
            rendered, skipped = render_previews(context, mats, force=self.force_all, operator=self)
        except Exception as exc:
            self.report({'ERROR'}, f"Preview render failed: {exc}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Rendered {rendered}; unchanged {skipped}")
        return {'FINISHED'}


class TSGMAT_OT_update_selected_previews(Operator):
    bl_idname = "tsg_mat.update_selected_previews"
    bl_label = "Update Selected Previews"

    def execute(self, context):
        mats = [bpy.data.materials.get(n) for n in selected_names(context.scene)]
        mats = [m for m in mats if m]
        if not mats:
            self.report({'WARNING'}, "No materials selected")
            return {'CANCELLED'}
        try:
            rendered, skipped = render_previews(context, mats, force=True, operator=self)
        except Exception as exc:
            self.report({'ERROR'}, f"Preview render failed: {exc}")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Rendered {rendered} selected preview(s)")
        return {'FINISHED'}



CLASSES = (
    TSGMAT_OT_add_tag,
    TSGMAT_OT_remove_tag,
    TSGMAT_OT_filter_tag,
    TSGMAT_OT_filter_menu,
    TSGMAT_OT_assign_tag,
    TSGMAT_OT_clear_tag,
    TSGMAT_OT_tag_menu,
    TSGMAT_OT_toggle_select,
    TSGMAT_OT_clear_selection,
    TSGMAT_OT_pick,
    TSGMAT_OT_assign,
    TSGMAT_OT_clear_materials,
    TSGMAT_OT_quick_assign,
    TSGMAT_OT_select_objects,
    TSGMAT_OT_create,
    TSGMAT_OT_duplicate,
    TSGMAT_OT_rename,
    TSGMAT_OT_delete,
    TSGMAT_OT_edit_shader,
    TSGMAT_OT_select_unused,
    TSGMAT_OT_delete_selected_unused,
    TSGMAT_OT_card_menu,
    TSGMAT_OT_update_previews,
    TSGMAT_OT_update_selected_previews,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
