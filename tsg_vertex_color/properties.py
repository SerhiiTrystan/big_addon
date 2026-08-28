import bpy
from bpy.props import FloatVectorProperty, StringProperty, CollectionProperty, IntProperty


class TSGVCOL_PG_color_preset(bpy.types.PropertyGroup):
    preset_id: StringProperty(name="Preset ID")
    name: StringProperty(name="Name")
    color: FloatVectorProperty(
        name="Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
        default=(1.0, 0.0, 0.0, 1.0),
    )


CLASSES = (TSGVCOL_PG_color_preset,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)

    bpy.types.Scene.tsg_vcol_color = FloatVectorProperty(
        name="ID Color",
        description="Color used to fill the selected objects",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
        default=(1.0, 0.0, 0.0, 1.0),
    )
    bpy.types.Scene.tsg_vcol_layer_name = StringProperty(
        name="Color Attribute",
        description="Color attribute used by TSG Vertex Color",
        default="ID_Map",
    )
    bpy.types.Scene.tsg_vcol_presets = CollectionProperty(type=TSGVCOL_PG_color_preset)
    bpy.types.Scene.tsg_vcol_preset_index = IntProperty(default=-1)


def unregister():
    for name in ("tsg_vcol_preset_index", "tsg_vcol_presets", "tsg_vcol_layer_name", "tsg_vcol_color"):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
