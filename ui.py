import bpy
import hashlib

from .properties import get_addon_preferences
from .tsg_vertex_color.ui import draw_tools as draw_vertex_color_tools


# Displays project entries and filters archived projects in the Project Manager list.
class TSG_UL_projects(bpy.types.UIList):
    """Project list. Real paths stay out of the main list by design."""

    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.label(text="", icon='PINNED' if item.pinned else 'BLANK1')
        row.label(text=item.name, icon='FILE_BLEND')
        if item.status == 'ARCHIVED':
            row.label(text="Archived", icon='PACKAGE')

    def filter_items(self, context, data, propname):
        items = getattr(data, propname)
        flags = [self.bitflag_filter_item] * len(items)
        if not context.scene.tsg_show_archived:
            for i, item in enumerate(items):
                if item.status == 'ARCHIVED':
                    flags[i] = 0
        return flags, []


def draw_projects(layout, context):
    scene = context.scene

    row = layout.row()
    row.template_list(
        "TSG_UL_projects", "",
        scene, "tsg_projects",
        scene, "tsg_project_index",
        rows=5,
    )
    col = row.column(align=True)
    col.operator("tsg.project_add", text="", icon='ADD')
    col.operator("tsg.project_remove", text="", icon='REMOVE')
    col.separator()
    col.operator("tsg.projects_reload", text="", icon='FILE_REFRESH')

    layout.prop(scene, "tsg_show_archived")

    if scene.tsg_projects and 0 <= scene.tsg_project_index < len(scene.tsg_projects):
        project = scene.tsg_projects[scene.tsg_project_index]
        box = layout.box()
        box.label(text=project.name, icon='FILE_BLEND')

        row = box.row(align=True)
        row.operator("tsg.project_open_latest", icon='FILE_FOLDER')
        row.operator("tsg.project_edit", text="Edit", icon='GREASEPENCIL')

        row = box.row(align=True)
        row.operator(
            "tsg.project_toggle_pin",
            text="Unpin" if project.pinned else "Pin",
            icon='PINNED' if project.pinned else 'UNPINNED',
        )
        row.operator(
            "tsg.project_toggle_archive",
            text="Restore" if project.status == 'ARCHIVED' else "Archive",
            icon='LOOP_BACK' if project.status == 'ARCHIVED' else 'PACKAGE',
        )

    layout.operator("tsg.project_open_json_location", icon='INFO')


def draw_uv(layout, context):
    scene = context.scene

    layout.operator(
        "tsg.uv_setup_maps",
        text="Setup map1 / map2 / map3",
        icon='GROUP_UVS',
    )
    layout.separator()

    layout.prop(scene, "tsg_uv_map_selector", text="UV Map")
    row = layout.row(align=True)
    row.operator("tsg.uv_set_active", icon='CHECKMARK')
    row.operator("tsg.uv_delete", text="Delete", icon='TRASH')

    row = layout.row(align=True)
    row.operator("tsg.uv_hide_by_map", text="Hide With UV", icon='HIDE_ON')
    row.operator("tsg.uv_unhide_all", text="Unhide All", icon='HIDE_OFF')

    layout.separator()
    layout.prop(scene, "tsg_uv_map_name", text="Name")
    row = layout.row(align=True)
    row.operator("tsg.uv_create", icon='ADD')
    row.operator("tsg.uv_rename", icon='GREASEPENCIL')


def draw_bridge(layout, context):
    prefs = get_addon_preferences(context)
    layout.label(text=(prefs.exchange_path if prefs else "//TSG_Exchange/"), icon='FILE_FOLDER')
    row = layout.row(align=True)
    row.operator("tsg.bridge_export", text="Export", icon='EXPORT')
    row.operator("tsg.bridge_import", text="Import", icon='IMPORT')
    layout.operator("tsg.bridge_clear", icon='TRASH')



def draw_script_holder_entry(layout, context):
    row = layout.row(align=True)
    row.operator("tsg_script.show_popup", text="Open TS Script Holder", icon='TEXT')
    row.operator("tsg_script.add", text="", icon='ADD')


def _validator_group_key(problem_type):
    digest = hashlib.sha1(problem_type.encode("utf-8")).hexdigest()[:12]
    return f"_tsg_validator_group_{digest}"


# Toggles the expanded state of a grouped validation problem in the UI.
class TSG_OT_validation_toggle_group(bpy.types.Operator):
    bl_idname = "tsg.validation_toggle_group"
    bl_label = "Expand / Collapse Validation Problem"
    bl_description = "Show or hide objects with this validation problem"

    problem_type: bpy.props.StringProperty()

    def execute(self, context):
        key = _validator_group_key(self.problem_type)
        wm = context.window_manager
        wm[key] = not bool(wm.get(key, False))
        return {'FINISHED'}


def draw_validator(layout, context):
    scene = context.scene

    row = layout.row(align=True)
    row.operator("tsg.validation_run", icon='VIEWZOOM')
    row.operator("tsg.validation_clear", text="Clear", icon='TRASH')

    results = scene.tsg_validation_results
    layout.label(text=f"Problems found: {len(results)}")
    if not results:
        layout.label(text="No validation results.", icon='INFO')
        return

    # Group the existing validator results by their current problem type.
    # The validation logic itself remains unchanged; this is UI-only grouping.
    groups = {}
    for index, item in enumerate(results):
        groups.setdefault(item.problem_type, []).append((index, item))

    wm = context.window_manager
    for problem_type, items in groups.items():
        key = _validator_group_key(problem_type)
        expanded = bool(wm.get(key, False))

        box = layout.box()
        header = box.row(align=True)
        op = header.operator(
            "tsg.validation_toggle_group",
            text="",
            icon='TRIA_DOWN' if expanded else 'TRIA_RIGHT',
            emboss=False,
        )
        op.problem_type = problem_type
        header.label(text=f"{problem_type} ({len(items)})", icon='ERROR')

        if not expanded:
            continue

        for index, item in items:
            row = box.row(align=True)
            op = row.operator(
                "tsg.validation_select_object",
                text=item.object_name or "<Missing Object>",
                icon='OBJECT_DATA',
            )
            op.result_index = index

            if item.element_type != 'NONE' and item.element_indices:
                op = row.operator(
                    "tsg.validation_select_elements",
                    text="",
                    icon='EDITMODE_HLT',
                )
                op.result_index = index


def _draw_popup_section(layout, prefs, prop_name, label, icon, draw_fn, context):
    box = layout.box()
    header = box.row(align=True)
    expanded = bool(getattr(prefs, prop_name, True)) if prefs else True
    if prefs:
        header.prop(
            prefs, prop_name,
            text=label,
            icon='TRIA_DOWN' if expanded else 'TRIA_RIGHT',
            emboss=False,
        )
    else:
        header.label(text=label, icon=icon)
    # Keep the tool icon visible while the triangle remains the state indicator.
    header.label(text='', icon=icon)
    if expanded:
        draw_fn(box, context)


# Opens the main TSG popup menu and draws its configurable tool sections.
class TSG_OT_show_popup(bpy.types.Operator):
    bl_idname = "tsg.show_popup"
    bl_label = "TSG Popup"

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=420)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        layout.label(text="TSG", icon='TOOL_SETTINGS')
        prefs = get_addon_preferences(context)

        _draw_popup_section(layout, prefs, "popup_show_projects", "Project Manager", 'FILEBROWSER', draw_projects, context)
        _draw_popup_section(layout, prefs, "popup_show_uv", "UV Manager", 'UV', draw_uv, context)
        _draw_popup_section(layout, prefs, "popup_show_bridge", "Bridge", 'EXPORT', draw_bridge, context)
        _draw_popup_section(layout, prefs, "popup_show_scripts", "TS Script Holder", 'TEXT', draw_script_holder_entry, context)
        _draw_popup_section(layout, prefs, "popup_show_vcol", "Vertex Color / ID Map", 'VPAINT_HLT', draw_vertex_color_tools, context)
        _draw_popup_section(layout, prefs, "popup_show_validator", "Validator", 'CHECKMARK', draw_validator, context)


# Defines the root TSG sidebar panel in the 3D View.
class TSG_PT_root(bpy.types.Panel):
    bl_label = "TSG"
    bl_idname = "TSG_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    def draw(self, context):
        self.layout.label(text="Toolset", icon='TOOL_SETTINGS')


# Provides the Project Manager section in the TSG sidebar.
class TSG_PT_projects(bpy.types.Panel):
    bl_label = "Project Manager"
    bl_idname = "TSG_PT_projects"
    bl_parent_id = "TSG_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    def draw(self, context):
        draw_projects(self.layout, context)


# Provides the UV Manager section in the TSG sidebar.
class TSG_PT_uv(bpy.types.Panel):
    bl_label = "UV Manager"
    bl_idname = "TSG_PT_uv"
    bl_parent_id = "TSG_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    def draw(self, context):
        draw_uv(self.layout, context)


# Provides the FBX exchange Bridge section in the TSG sidebar.
class TSG_PT_bridge(bpy.types.Panel):
    bl_label = "Bridge"
    bl_idname = "TSG_PT_bridge"
    bl_parent_id = "TSG_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    def draw(self, context):
        draw_bridge(self.layout, context)


# Provides Vertex Color and ID Map tools in the TSG sidebar.
class TSG_PT_vertex_color(bpy.types.Panel):
    bl_label = "Vertex Color / ID Map"
    bl_idname = "TSG_PT_vertex_color"
    bl_parent_id = "TSG_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    def draw(self, context):
        draw_vertex_color_tools(self.layout, context, popup=False)


# Provides the scene validation results and selection tools in the TSG sidebar.
class TSG_PT_validator(bpy.types.Panel):
    bl_label = "Validator"
    bl_idname = "TSG_PT_validator"
    bl_parent_id = "TSG_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG'

    def draw(self, context):
        draw_validator(self.layout, context)


CLASSES = (
    TSG_UL_projects,
    TSG_OT_validation_toggle_group,
    TSG_OT_show_popup,
    TSG_PT_root,
    TSG_PT_projects,
    TSG_PT_uv,
    TSG_PT_bridge,
    TSG_PT_vertex_color,
    TSG_PT_validator,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
