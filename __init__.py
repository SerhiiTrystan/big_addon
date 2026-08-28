bl_info = {
    "name": "TSG",
    "author": "TS, OpenAI",
    "version": (0, 3, 18),
    "blender": (5, 0, 0),
    "location": "View3D > Sidebar > TSG",
    "description": "TSG tools with integrated Vertex Color ID tools, TSG Mat and TS Script Holder",
    "category": "3D View",
}

from . import properties, operators, ui, tsg_mat, tsg_vertex_color, tsg_script_holder


def register():
    properties.register()
    operators.register()
    ui.register()
    tsg_mat.register()
    tsg_vertex_color.register()
    tsg_script_holder.register()
    properties.register_popup_keymap()


def unregister():
    properties.unregister_popup_keymap()
    tsg_script_holder.unregister()
    tsg_vertex_color.unregister()
    tsg_mat.unregister()
    ui.unregister()
    operators.unregister()
    properties.unregister()
