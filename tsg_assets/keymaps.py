import bpy

addon_keymaps = []


def unregister():
    wm = getattr(bpy.context, "window_manager", None)
    if wm and wm.keyconfigs and wm.keyconfigs.addon:
        for km, kmi in addon_keymaps:
            try:
                km.keymap_items.remove(kmi)
            except Exception:
                pass
    addon_keymaps.clear()


def register():
    unregister()
    wm = getattr(bpy.context, "window_manager", None)
    if not wm or not wm.keyconfigs or not wm.keyconfigs.addon:
        return

    from ..properties import get_addon_preferences
    prefs = get_addon_preferences()
    if not prefs:
        return

    km = wm.keyconfigs.addon.keymaps.new(name='3D View', space_type='VIEW_3D')
    kmi = km.keymap_items.new(
        "wm.call_menu_pie",
        type=prefs.assets_pie_key,
        value='PRESS',
        shift=prefs.assets_pie_shift,
        ctrl=prefs.assets_pie_ctrl,
        alt=prefs.assets_pie_alt,
    )
    kmi.properties.name = "TSGASSETS_MT_pie"
    addon_keymaps.append((km, kmi))
