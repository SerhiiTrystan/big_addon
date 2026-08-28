from __future__ import annotations

import bpy
from bpy.props import EnumProperty, PointerProperty, StringProperty
from bpy.types import PropertyGroup


def asset_library_items(self, context):
    items = []
    try:
        libraries = context.preferences.filepaths.asset_libraries
        for index, library in enumerate(libraries):
            if not getattr(library, "enabled", True):
                continue
            name = library.name or f"Library {index + 1}"
            items.append((name, name, library.path, 'ASSET_MANAGER', index))
    except Exception:
        pass

    if not items:
        items.append(("__NONE__", "No Asset Libraries", "Add one in Preferences > File Paths", 'ERROR', 0))
    return items


class TSGAssetSettings(PropertyGroup):
    library_name: EnumProperty(
        name="Library",
        description="Blender Asset Library used as storage",
        items=asset_library_items,
    )

    asset_type: EnumProperty(
        name="Type",
        items=(
            ('OBJECT', "Object", "Single reusable object"),
            ('ASSEMBLY', "Assembly", "Multiple related objects saved as one Collection Asset"),
            ('DECAL', "Decal", "Decal object; placement tools will be added later"),
            ('MATERIAL', "Material", "Active material"),
        ),
        default='OBJECT',
    )

    set_name: StringProperty(
        name="Set / Folder",
        description="Independent set filter; also used as a physical subfolder and catalog root",
        default="Default",
    )

    catalog_path: StringProperty(
        name="Catalog",
        description="Nested Blender Asset Catalog inside the selected set, e.g. Mechanical/Tracks",
        default="",
    )

    asset_name: StringProperty(
        name="Asset Name",
        default="",
    )

    tags: StringProperty(
        name="Tags",
        description="Comma-separated Blender asset tags",
        default="",
    )


classes = (TSGAssetSettings,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.tsg_asset_settings = PointerProperty(type=TSGAssetSettings)


def unregister():
    if hasattr(bpy.types.Scene, "tsg_asset_settings"):
        del bpy.types.Scene.tsg_asset_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
