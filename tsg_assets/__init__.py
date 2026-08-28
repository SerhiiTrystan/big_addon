from . import properties, operators, ui, keymaps


def register():
    properties.register()
    operators.register()
    ui.register()
    keymaps.register()


def unregister():
    keymaps.unregister()
    ui.unregister()
    operators.unregister()
    properties.unregister()
