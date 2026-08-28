from __future__ import annotations

import bpy
from bpy.props import EnumProperty, StringProperty
from bpy.types import Operator

from .asset_utils import (
    create_asset,
    find_external_object_dependencies,
    get_asset_library,
)


def _selected_objects(context):
    return list(context.selected_objects or [])


def _unique_materials(objects):
    """Return unique non-null materials used by the supplied objects, preserving order."""
    found = []
    seen = set()
    for obj in objects:
        for slot in getattr(obj, "material_slots", []):
            mat = slot.material
            if mat is None:
                continue
            pointer = mat.as_pointer()
            if pointer in seen:
                continue
            seen.add(pointer)
            found.append(mat)
    return found


def _mode_objects(context, mode):
    if mode in {'OBJECT', 'OBJECT_MATERIALS', 'DECAL'}:
        return [context.active_object] if context.active_object else []
    if mode in {'ASSEMBLY', 'ASSEMBLY_MATERIALS', 'MATERIALS'}:
        return _selected_objects(context)
    return []


class TSGASSETS_OT_guess_asset_name(Operator):
    bl_idname = "tsg_assets.guess_asset_name"
    bl_label = "Use Active Name"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        settings = context.scene.tsg_asset_settings
        if settings.asset_type == 'MATERIAL':
            obj = context.active_object
            if obj and obj.active_material:
                settings.asset_name = obj.active_material.name
        elif settings.asset_type == 'ASSEMBLY':
            if context.active_object:
                settings.asset_name = context.active_object.name + " Assembly"
        elif context.active_object:
            settings.asset_name = context.active_object.name
        return {'FINISHED'}


class TSGASSETS_OT_choose_type(Operator):
    bl_idname = "tsg_assets.choose_type"
    bl_label = "Choose TSG Asset Type"
    bl_options = {'INTERNAL'}

    asset_type: EnumProperty(
        items=(
            ('OBJECT', "Object", ""),
            ('ASSEMBLY', "Assembly", ""),
            ('DECAL', "Decal", ""),
            ('MATERIAL', "Material", ""),
        )
    )

    def execute(self, context):
        context.scene.tsg_asset_settings.asset_type = self.asset_type
        bpy.ops.tsg_assets.guess_asset_name()
        bpy.ops.tsg_assets.show_popup('INVOKE_DEFAULT')
        return {'FINISHED'}


class TSGASSETS_OT_add_asset(Operator):
    bl_idname = "tsg_assets.add_asset"
    bl_label = "Add to TSG Asset Library"
    bl_description = "Choose what to create from the current viewport selection"
    bl_options = {'REGISTER'}

    add_mode: EnumProperty(
        name="Add",
        description="What to create from the current viewport selection",
        items=(
            ('OBJECT', "Object", "Create the active object as an Object Asset", 'OBJECT_DATA', 0),
            ('MATERIALS', "Materials", "Create all unique materials used by the selected objects as separate Material Assets", 'MATERIAL', 1),
            ('OBJECT_MATERIALS', "Object + Materials", "Create the active object plus its materials as separate assets", 'MATERIAL_DATA', 2),
            ('ASSEMBLY', "Assembly", "Create all selected objects as one Collection Asset", 'OUTLINER_COLLECTION', 3),
            ('ASSEMBLY_MATERIALS', "Assembly + Materials", "Create the selected assembly plus all unique materials used by it", 'GROUP', 4),
            ('DECAL', "Decal", "Create the active object as a Decal Asset", 'IMAGE_DATA', 5),
        ),
        default='OBJECT',
    )

    warning_text: StringProperty(default="", options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def _guess_mode(self, context):
        settings = context.scene.tsg_asset_settings
        if settings.asset_type == 'ASSEMBLY':
            return 'ASSEMBLY'
        if settings.asset_type == 'MATERIAL':
            return 'MATERIALS'
        if settings.asset_type == 'DECAL':
            return 'DECAL'
        return 'OBJECT'

    def invoke(self, context, event):
        self.add_mode = self._guess_mode(context)
        return context.window_manager.invoke_props_dialog(self, width=480)

    def draw(self, context):
        layout = self.layout
        settings = context.scene.tsg_asset_settings

        layout.label(text="What do you want to add from the viewport?", icon='ASSET_MANAGER')
        layout.prop(self, "add_mode", text="")

        box = layout.box()
        if self.add_mode in {'OBJECT', 'OBJECT_MATERIALS', 'DECAL'}:
            obj = context.active_object
            box.label(text=f"Active: {obj.name if obj else 'None'}", icon='OBJECT_DATA')
        else:
            objects = _selected_objects(context)
            box.label(text=f"Selected objects: {len(objects)}", icon='RESTRICT_SELECT_OFF')

        mat_objects = _mode_objects(context, self.add_mode)
        materials = _unique_materials(mat_objects)
        if self.add_mode in {'MATERIALS', 'OBJECT_MATERIALS', 'ASSEMBLY_MATERIALS'}:
            box.label(text=f"Unique materials: {len(materials)}", icon='MATERIAL')
            if materials:
                names = ", ".join(mat.name for mat in materials[:5])
                if len(materials) > 5:
                    names += f" (+{len(materials) - 5})"
                box.label(text=names)

        if self.add_mode in {'ASSEMBLY', 'ASSEMBLY_MATERIALS'}:
            external = find_external_object_dependencies(_selected_objects(context))
            if external:
                warn = layout.box()
                warn.alert = True
                warn.label(text=f"External dependencies: {len(external)}", icon='ERROR')
                names = ", ".join(obj.name for obj in external[:5])
                if len(external) > 5:
                    names += f" (+{len(external) - 5})"
                warn.label(text=names)
                warn.label(text="They remain linked in this MVP so the assembly does not break.")

        info = layout.box()
        info.label(text=f"Library: {settings.library_name}", icon='ASSET_MANAGER')
        info.label(text=f"Set: {settings.set_name or 'Default'}")
        if settings.catalog_path:
            info.label(text=f"Catalog: {settings.catalog_path}")

    def _base_name(self, context, asset_type):
        settings = context.scene.tsg_asset_settings
        typed = settings.asset_name.strip()
        if typed:
            return typed
        obj = context.active_object
        if asset_type == 'MATERIAL':
            return "TSG Material"
        if asset_type == 'ASSEMBLY':
            return (obj.name + " Assembly") if obj else "TSG Assembly"
        return obj.name if obj else "TSG Asset"

    def _create(self, context, library, *, asset_type, name, source_object=None, source_objects=None, source_material=None):
        settings = context.scene.tsg_asset_settings
        return create_asset(
            context,
            asset_type=asset_type,
            library_root=library.path,
            set_name=settings.set_name,
            catalog_path=settings.catalog_path,
            asset_name=name,
            user_tags=settings.tags,
            source_object=source_object,
            source_objects=source_objects,
            source_material=source_material,
        )

    def execute(self, context):
        settings = context.scene.tsg_asset_settings
        library = get_asset_library(context, settings.library_name)
        if library is None:
            self.report({'ERROR'}, "Select a Blender Asset Library in TSG settings")
            return {'CANCELLED'}
        if not library.path:
            self.report({'ERROR'}, "Selected Asset Library has no path")
            return {'CANCELLED'}

        active = context.active_object
        selected = _selected_objects(context)
        mode = self.add_mode

        if mode in {'OBJECT', 'OBJECT_MATERIALS', 'DECAL'} and active is None:
            self.report({'ERROR'}, "No active object")
            return {'CANCELLED'}
        if mode in {'ASSEMBLY', 'ASSEMBLY_MATERIALS', 'MATERIALS'} and not selected:
            self.report({'ERROR'}, "No selected objects")
            return {'CANCELLED'}

        created = []
        try:
            if mode == 'OBJECT':
                name = self._base_name(context, 'OBJECT')
                created.append(self._create(context, library, asset_type='OBJECT', name=name, source_object=active))

            elif mode == 'DECAL':
                name = self._base_name(context, 'DECAL')
                created.append(self._create(context, library, asset_type='DECAL', name=name, source_object=active))

            elif mode == 'ASSEMBLY':
                name = self._base_name(context, 'ASSEMBLY')
                created.append(self._create(context, library, asset_type='ASSEMBLY', name=name, source_objects=selected))

            elif mode == 'MATERIALS':
                materials = _unique_materials(selected)
                if not materials:
                    self.report({'ERROR'}, "Selected objects do not use any materials")
                    return {'CANCELLED'}
                for mat in materials:
                    created.append(self._create(context, library, asset_type='MATERIAL', name=mat.name, source_material=mat))

            elif mode == 'OBJECT_MATERIALS':
                name = self._base_name(context, 'OBJECT')
                created.append(self._create(context, library, asset_type='OBJECT', name=name, source_object=active))
                materials = _unique_materials([active])
                for mat in materials:
                    created.append(self._create(context, library, asset_type='MATERIAL', name=mat.name, source_material=mat))

            elif mode == 'ASSEMBLY_MATERIALS':
                name = self._base_name(context, 'ASSEMBLY')
                created.append(self._create(context, library, asset_type='ASSEMBLY', name=name, source_objects=selected))
                materials = _unique_materials(selected)
                for mat in materials:
                    created.append(self._create(context, library, asset_type='MATERIAL', name=mat.name, source_material=mat))

            else:
                self.report({'ERROR'}, f"Unsupported add mode: {mode}")
                return {'CANCELLED'}

        except Exception as exc:
            self.report({'ERROR'}, f"TSG asset export failed: {exc}")
            return {'CANCELLED'}

        self.report({'INFO'}, f"Created {len(created)} asset(s) in {settings.set_name or 'Default'}")
        return {'FINISHED'}


classes = (
    TSGASSETS_OT_guess_asset_name,
    TSGASSETS_OT_choose_type,
    TSGASSETS_OT_add_asset,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
