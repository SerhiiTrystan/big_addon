import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy.types import PropertyGroup


class TSGMatName(PropertyGroup):
    name: StringProperty(name="Name")


CLASSES = (TSGMatName,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)

    bpy.types.Scene.tsg_mat_search = StringProperty(name="Search")
    bpy.types.Scene.tsg_mat_active_tag = StringProperty(name="Active Tag", default="__ALL__")
    bpy.types.Scene.tsg_mat_isolate = BoolProperty(name="Isolate Selected", default=False)
    bpy.types.Scene.tsg_mat_selected = bpy.props.CollectionProperty(type=TSGMatName)
    bpy.types.Scene.tsg_mat_resolution = IntProperty(name="Preview Size", default=256, min=64, max=1024, step=64)
    bpy.types.Scene.tsg_mat_samples = IntProperty(name="Samples", default=32, min=1, max=512)
    bpy.types.Scene.tsg_mat_preview_mode = EnumProperty(
        name="Preview Updates",
        items=(
            ('MANUAL', "Manual", "Only update when you press a render/update button"),
            ('DETECT', "Detect Changes", "Periodically detect changes without rendering"),
            ('AUTO', "Auto Render", "Periodically render only changed previews"),
        ),
        default='DETECT',
    )
    bpy.types.Scene.tsg_mat_check_interval = FloatProperty(
        name="Check Interval", default=2.0, min=1.0, max=60.0
    )

    bpy.types.Scene.tsg_mat_popup_materials = BoolProperty(name="Popup Materials", default=True)
    bpy.types.Scene.tsg_mat_popup_tags = BoolProperty(name="Popup Tags & Filters", default=False)
    bpy.types.Scene.tsg_mat_popup_actions = BoolProperty(name="Popup Actions & Cleanup", default=False)
    bpy.types.Scene.tsg_mat_popup_previews = BoolProperty(name="Popup Preview Cache", default=False)


def unregister():
    for name in (
        "tsg_mat_check_interval", "tsg_mat_preview_mode", "tsg_mat_samples",
        "tsg_mat_resolution", "tsg_mat_selected", "tsg_mat_isolate",
        "tsg_mat_popup_previews", "tsg_mat_popup_actions", "tsg_mat_popup_tags",
        "tsg_mat_popup_materials", "tsg_mat_active_tag", "tsg_mat_search",
    ):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
