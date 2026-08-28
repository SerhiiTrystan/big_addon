from . import properties, operators, ui, keymaps


def _load_presets_handler(_dummy=None):
    import bpy
    try:
        for scene in bpy.data.scenes:
            override = bpy.context.copy()
            override["scene"] = scene
            # UI will sync lazily; this makes sure file changes never carry stale entries.
            scene.tsg_vcol_presets.clear()
            scene.tsg_vcol_preset_index = -1
    except Exception:
        pass


def register():
    import bpy
    properties.register()
    operators.register()
    ui.register()
    keymaps.register()
    if _load_presets_handler not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_load_presets_handler)
    try:
        operators._sync_presets(bpy.context)
    except Exception:
        pass


def unregister():
    import bpy
    if _load_presets_handler in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_load_presets_handler)
    keymaps.unregister()
    ui.unregister()
    operators.unregister()
    properties.unregister()
