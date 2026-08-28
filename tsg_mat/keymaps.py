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
        "tsg_mat.show_popup",
        type=prefs.mat_popup_key or 'M',
        value='PRESS',
        shift=prefs.mat_popup_shift,
        ctrl=prefs.mat_popup_ctrl,
        alt=prefs.mat_popup_alt,
    )
    addon_keymaps.append((km, kmi))

    kmi = km.keymap_items.new(
        "tsg_mat.show_quick_popup",
        type=prefs.mat_quick_popup_key or 'M',
        value='PRESS',
        shift=prefs.mat_quick_popup_shift,
        ctrl=prefs.mat_quick_popup_ctrl,
        alt=prefs.mat_quick_popup_alt,
    )
    addon_keymaps.append((km, kmi))

    kmi = km.keymap_items.new(
        "tsg_mat.select_objects",
        type=prefs.mat_select_objects_key or 'M',
        value='PRESS',
        shift=prefs.mat_select_objects_shift,
        ctrl=prefs.mat_select_objects_ctrl,
        alt=prefs.mat_select_objects_alt,
    )
    addon_keymaps.append((km, kmi))
