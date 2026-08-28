from . import properties, operators, ui, preview, keymaps


def register():
    properties.register()
    operators.register()
    ui.register()
    preview.register()
    keymaps.register()


def unregister():
    keymaps.unregister()
    preview.unregister()
    ui.unregister()
    operators.unregister()
    properties.unregister()
