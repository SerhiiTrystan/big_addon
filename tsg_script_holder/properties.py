import bpy


class TSGSCRIPT_PG_item(bpy.types.PropertyGroup):
    script_id: bpy.props.StringProperty(name="Script ID")
    name: bpy.props.StringProperty(name="Name")


CLASSES = (TSGSCRIPT_PG_item,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.tsg_script_holder_items = bpy.props.CollectionProperty(type=TSGSCRIPT_PG_item)
    bpy.types.Scene.tsg_script_holder_index = bpy.props.IntProperty(default=0)


def unregister():
    for name in ('tsg_script_holder_index', 'tsg_script_holder_items'):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
