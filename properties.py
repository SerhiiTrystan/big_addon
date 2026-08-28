import bpy
from bpy.types import Operator


# -----------------------------------------------------------------------------
# Shared properties / addon preferences
# -----------------------------------------------------------------------------


POPUP_KEY_ITEMS = [
    (chr(code), chr(code), f"Use {chr(code)} as popup hotkey")
    for code in range(ord('A'), ord('Z') + 1)
]

addon_keymaps = []


def get_addon_preferences(context=None):
    context = context or bpy.context
    preferences = getattr(context, "preferences", None)
    if not preferences:
        return None
    return preferences.addons.get(__package__).preferences if __package__ in preferences.addons else None


def get_exchange_path(context=None):
    prefs = get_addon_preferences(context)
    if prefs and prefs.exchange_path:
        return bpy.path.abspath(prefs.exchange_path)
    return bpy.path.abspath("//TSG_Exchange/")


def unregister_popup_keymap():
    wm = getattr(bpy.context, "window_manager", None)
    if not wm or not wm.keyconfigs or not wm.keyconfigs.addon:
        addon_keymaps.clear()
        return

    for km, kmi in addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    addon_keymaps.clear()


def register_popup_keymap():
    unregister_popup_keymap()

    wm = getattr(bpy.context, "window_manager", None)
    if not wm or not wm.keyconfigs or not wm.keyconfigs.addon:
        return

    prefs = get_addon_preferences()
    key_type = prefs.popup_key if prefs else 'Q'
    shift = prefs.popup_shift if prefs else True
    ctrl = prefs.popup_ctrl if prefs else False
    alt = prefs.popup_alt if prefs else False

    km = wm.keyconfigs.addon.keymaps.new(name='3D View', space_type='VIEW_3D')
    kmi = km.keymap_items.new(
        "tsg.show_popup",
        type=key_type,
        value='PRESS',
        shift=shift,
        ctrl=ctrl,
        alt=alt,
    )
    addon_keymaps.append((km, kmi))


def _update_popup_keymap(self, context):
    register_popup_keymap()


def _update_mat_popup_keymap(self, context):
    # Imported lazily so root preferences stay independent from TSG Mat internals.
    try:
        from .tsg_mat import keymaps
        keymaps.register()
    except Exception:
        pass


def _update_mat_quick_popup_keymap(self, context):
    try:
        from .tsg_mat import keymaps
        keymaps.register()
    except Exception:
        pass


def _update_mat_select_objects_keymap(self, context):
    try:
        from .tsg_mat import keymaps
        keymaps.register()
    except Exception:
        pass


def _update_vcol_keymap(self, context):
    try:
        from .tsg_vertex_color import keymaps
        keymaps.register()
    except Exception:
        pass



def uv_map_items(self, context):
    """Build a UV map selector from currently selected mesh objects."""
    names = set()
    if context:
        for obj in context.selected_objects:
            if obj.type == 'MESH':
                names.update(uv.name for uv in obj.data.uv_layers)

    if not names:
        return [("", "No UV Maps", "No UV maps found on selected mesh objects")]

    return [(name, name, "") for name in sorted(names)]


def _hotkey_label(key, ctrl=False, shift=False, alt=False):
    parts = []
    if ctrl:
        parts.append("Ctrl")
    if shift:
        parts.append("Shift")
    if alt:
        parts.append("Alt")
    parts.append(key or "None")
    return " + ".join(parts)


class TSG_OT_capture_hotkey(Operator):
    bl_idname = "tsg.capture_hotkey"
    bl_label = "Capture Hotkey"
    bl_description = "Click this field, then press a key or key combination. Esc cancels"

    target: bpy.props.EnumProperty(
        items=(
            ('TSG', "TSG Popup", ""),
            ('MAT', "TSG Mat Popup", ""),
            ('MAT_QUICK', "TSG Mat Quick Popup", ""),
            ('MAT_SELECT_OBJECTS', "TSG Mat Select Objects", ""),
            ('VCOL', "TSG Vertex Color Popup", ""),
            ('VCOL_SELECT_OBJECTS', "TSG Vertex Color Select Objects", ""),
        )
    )

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        try:
            context.workspace.status_text_set("TSG Hotkey Capture: press a key or combination (Esc cancels)")
        except Exception:
            pass
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'ESC' and event.value == 'PRESS':
            try:
                context.workspace.status_text_set(None)
            except Exception:
                pass
            return {'CANCELLED'}

        if event.value != 'PRESS':
            return {'RUNNING_MODAL'}

        ignored = {
            'LEFT_SHIFT', 'RIGHT_SHIFT', 'LEFT_CTRL', 'RIGHT_CTRL',
            'LEFT_ALT', 'RIGHT_ALT', 'OSKEY', 'CAPSLOCK',
            'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'TIMER',
        }
        if event.type in ignored or event.type.startswith('NDOF_'):
            return {'RUNNING_MODAL'}
        if 'MOUSE' in event.type or 'WHEEL' in event.type:
            return {'RUNNING_MODAL'}

        prefs = get_addon_preferences(context)
        if not prefs:
            return {'CANCELLED'}

        mapping = {
            'TSG': ('popup_key', 'popup_ctrl', 'popup_shift', 'popup_alt', register_popup_keymap),
            'MAT': ('mat_popup_key', 'mat_popup_ctrl', 'mat_popup_shift', 'mat_popup_alt', _update_mat_popup_keymap),
            'MAT_QUICK': ('mat_quick_popup_key', 'mat_quick_popup_ctrl', 'mat_quick_popup_shift', 'mat_quick_popup_alt', _update_mat_quick_popup_keymap),
            'MAT_SELECT_OBJECTS': ('mat_select_objects_key', 'mat_select_objects_ctrl', 'mat_select_objects_shift', 'mat_select_objects_alt', _update_mat_select_objects_keymap),
            'VCOL': ('vcol_popup_key', 'vcol_popup_ctrl', 'vcol_popup_shift', 'vcol_popup_alt', _update_vcol_keymap),
            'VCOL_SELECT_OBJECTS': ('vcol_select_objects_key', 'vcol_select_objects_ctrl', 'vcol_select_objects_shift', 'vcol_select_objects_alt', _update_vcol_keymap),
        }
        key_prop, ctrl_prop, shift_prop, alt_prop, refresh = mapping[self.target]
        setattr(prefs, key_prop, event.type)
        setattr(prefs, ctrl_prop, bool(event.ctrl))
        setattr(prefs, shift_prop, bool(event.shift))
        setattr(prefs, alt_prop, bool(event.alt))
        try:
            refresh(prefs, context)
        except TypeError:
            refresh()
        try:
            context.workspace.status_text_set(None)
        except Exception:
            pass
        self.report({'INFO'}, f"Hotkey saved: {_hotkey_label(event.type, event.ctrl, event.shift, event.alt)}")
        return {'FINISHED'}


class TSG_ProjectItem(bpy.types.PropertyGroup):
    project_id: bpy.props.StringProperty(name="Project ID")
    name: bpy.props.StringProperty(name="Project Name")
    folder_path: bpy.props.StringProperty(name="Folder Path", subtype='DIR_PATH')
    status: bpy.props.EnumProperty(
        name="Status",
        items=(
            ('ACTIVE', "Active", "Active project"),
            ('ARCHIVED', "Archived", "Archived project"),
        ),
        default='ACTIVE',
    )
    pinned: bpy.props.BoolProperty(name="Pinned", default=False)


class TSG_ValidationResult(bpy.types.PropertyGroup):
    category: bpy.props.StringProperty(name="Category")
    problem_type: bpy.props.StringProperty(name="Problem Type")
    object_name: bpy.props.StringProperty(name="Object Name")
    description: bpy.props.StringProperty(name="Description")
    element_type: bpy.props.EnumProperty(
        name="Element Type",
        items=(
            ('NONE', "None", "No mesh element selection"),
            ('VERT', "Vertex", "Vertex indices"),
            ('EDGE', "Edge", "Edge indices"),
            ('FACE', "Face", "Face indices"),
        ),
        default='NONE',
    )
    element_indices: bpy.props.StringProperty(name="Element Indices")


class TSG_AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    exchange_path: bpy.props.StringProperty(
        name="Exchange Folder",
        description="Folder used by the Blender/Maya exchange bridge",
        subtype='DIR_PATH',
        default="//TSG_Exchange/",
    )
    popup_key: bpy.props.StringProperty(name="Popup Key", default='Q')
    popup_shift: bpy.props.BoolProperty(
        name="Shift",
        default=True,
        update=_update_popup_keymap,
    )
    popup_ctrl: bpy.props.BoolProperty(
        name="Ctrl",
        default=False,
        update=_update_popup_keymap,
    )
    popup_alt: bpy.props.BoolProperty(
        name="Alt",
        default=False,
        update=_update_popup_keymap,
    )

    # Main popup section visibility. Stored in addon preferences so the
    # user's compact/expanded layout survives popup reopening and Blender restarts.
    popup_show_projects: bpy.props.BoolProperty(name="Project Manager", default=True)
    popup_show_uv: bpy.props.BoolProperty(name="UV Manager", default=True)
    popup_show_bridge: bpy.props.BoolProperty(name="Bridge", default=True)
    popup_show_scripts: bpy.props.BoolProperty(name="TS Script Holder", default=True)
    popup_show_vcol: bpy.props.BoolProperty(name="Vertex Color / ID Map", default=True)
    popup_show_validator: bpy.props.BoolProperty(name="Validator", default=True)

    mat_popup_key: bpy.props.StringProperty(name="TSG Mat Popup Key", default='M')
    mat_popup_shift: bpy.props.BoolProperty(
        name="Shift", default=True, update=_update_mat_popup_keymap,
    )
    mat_popup_ctrl: bpy.props.BoolProperty(
        name="Ctrl", default=False, update=_update_mat_popup_keymap,
    )
    mat_popup_alt: bpy.props.BoolProperty(
        name="Alt", default=False, update=_update_mat_popup_keymap,
    )

    mat_quick_popup_key: bpy.props.StringProperty(name="TSG Mat Quick Popup Key", default='M')
    mat_quick_popup_shift: bpy.props.BoolProperty(name="Shift", default=True, update=_update_mat_quick_popup_keymap)
    mat_quick_popup_ctrl: bpy.props.BoolProperty(name="Ctrl", default=False, update=_update_mat_quick_popup_keymap)
    mat_quick_popup_alt: bpy.props.BoolProperty(name="Alt", default=True, update=_update_mat_quick_popup_keymap)

    mat_select_objects_key: bpy.props.StringProperty(name="TSG Mat Select Objects Key", default='M')
    mat_select_objects_shift: bpy.props.BoolProperty(name="Shift", default=True, update=_update_mat_select_objects_keymap)
    mat_select_objects_ctrl: bpy.props.BoolProperty(name="Ctrl", default=True, update=_update_mat_select_objects_keymap)
    mat_select_objects_alt: bpy.props.BoolProperty(name="Alt", default=False, update=_update_mat_select_objects_keymap)

    vcol_popup_key: bpy.props.StringProperty(name="TSG Vertex Color Popup Key", default='V')
    vcol_popup_shift: bpy.props.BoolProperty(name="Shift", default=True, update=_update_vcol_keymap)
    vcol_popup_ctrl: bpy.props.BoolProperty(name="Ctrl", default=False, update=_update_vcol_keymap)
    vcol_popup_alt: bpy.props.BoolProperty(name="Alt", default=False, update=_update_vcol_keymap)

    vcol_select_objects_key: bpy.props.StringProperty(name="TSG Vertex Color Select Objects Key", default='V')
    vcol_select_objects_shift: bpy.props.BoolProperty(name="Shift", default=True, update=_update_vcol_keymap)
    vcol_select_objects_ctrl: bpy.props.BoolProperty(name="Ctrl", default=True, update=_update_vcol_keymap)
    vcol_select_objects_alt: bpy.props.BoolProperty(name="Alt", default=False, update=_update_vcol_keymap)


    def draw(self, context):
        layout = self.layout
        layout.label(text="Bridge")
        layout.prop(self, "exchange_path")

        layout.separator()
        layout.label(text="Hotkeys", icon='KEYINGSET')

        row = layout.row(align=True)
        row.label(text="TSG Popup")
        op = row.operator(
            "tsg.capture_hotkey",
            text=_hotkey_label(self.popup_key, self.popup_ctrl, self.popup_shift, self.popup_alt),
            icon='KEYTYPE_KEYFRAME_VEC',
        )
        op.target = 'TSG'

        row = layout.row(align=True)
        row.label(text="TSG Mat Popup")
        op = row.operator(
            "tsg.capture_hotkey",
            text=_hotkey_label(self.mat_popup_key, self.mat_popup_ctrl, self.mat_popup_shift, self.mat_popup_alt),
            icon='KEYTYPE_KEYFRAME_VEC',
        )
        op.target = 'MAT'

        row = layout.row(align=True)
        row.label(text="TSG Mat Quick Popup")
        op = row.operator(
            "tsg.capture_hotkey",
            text=_hotkey_label(self.mat_quick_popup_key, self.mat_quick_popup_ctrl, self.mat_quick_popup_shift, self.mat_quick_popup_alt),
            icon='KEYTYPE_KEYFRAME_VEC',
        )
        op.target = 'MAT_QUICK'

        row = layout.row(align=True)
        row.label(text="TSG Mat Select Objects")
        op = row.operator(
            "tsg.capture_hotkey",
            text=_hotkey_label(self.mat_select_objects_key, self.mat_select_objects_ctrl, self.mat_select_objects_shift, self.mat_select_objects_alt),
            icon='KEYTYPE_KEYFRAME_VEC',
        )
        op.target = 'MAT_SELECT_OBJECTS'

        row = layout.row(align=True)
        row.label(text="TSG Vertex Color Popup")
        op = row.operator(
            "tsg.capture_hotkey",
            text=_hotkey_label(self.vcol_popup_key, self.vcol_popup_ctrl, self.vcol_popup_shift, self.vcol_popup_alt),
            icon='KEYTYPE_KEYFRAME_VEC',
        )
        op.target = 'VCOL'

        row = layout.row(align=True)
        row.label(text="TSG Vertex Color Select Objects")
        op = row.operator(
            "tsg.capture_hotkey",
            text=_hotkey_label(self.vcol_select_objects_key, self.vcol_select_objects_ctrl, self.vcol_select_objects_shift, self.vcol_select_objects_alt),
            icon='KEYTYPE_KEYFRAME_VEC',
        )
        op.target = 'VCOL_SELECT_OBJECTS'

        layout.label(text="Click a hotkey field, then press the new key combination.", icon='INFO')
        layout.label(text="Saved automatically. Esc cancels capture.")



CLASSES = (
    TSG_OT_capture_hotkey,
    TSG_ProjectItem,
    TSG_ValidationResult,
    TSG_AddonPreferences,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)

    # UV manager
    bpy.types.Scene.tsg_uv_map_selector = bpy.props.EnumProperty(
        name="UV Maps",
        description="UV map found on selected mesh objects",
        items=uv_map_items,
    )
    bpy.types.Scene.tsg_uv_map_name = bpy.props.StringProperty(
        name="UV Map Name",
        default="map1",
    )

    # Project manager
    bpy.types.Scene.tsg_projects = bpy.props.CollectionProperty(type=TSG_ProjectItem)
    bpy.types.Scene.tsg_project_index = bpy.props.IntProperty(default=0)
    bpy.types.Scene.tsg_show_archived = bpy.props.BoolProperty(
        name="Show Archived",
        default=False,
    )

    # Validator
    bpy.types.Scene.tsg_validation_results = bpy.props.CollectionProperty(
        type=TSG_ValidationResult
    )
    bpy.types.Scene.tsg_validation_index = bpy.props.IntProperty(default=0)


def unregister():
    for name in (
        "tsg_validation_index",
        "tsg_validation_results",
        "tsg_show_archived",
        "tsg_project_index",
        "tsg_projects",

        "tsg_uv_map_name",
        "tsg_uv_map_selector",
    ):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)

    unregister_popup_keymap()

    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
