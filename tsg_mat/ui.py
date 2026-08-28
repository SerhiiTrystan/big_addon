import bpy
from bpy.types import Operator, Panel

from .utils import load_cache, get_material_tag, selected_names, material_list
from .preview import get_preview_icon_id, preview_state


def draw_tags(layout, context):
    scene = context.scene
    tags = load_cache()["tags"]
    row = layout.row(align=True)
    op = row.operator("tsg_mat.filter_tag", text="All", depress=scene.tsg_mat_active_tag in {"", "__ALL__"})
    op.tag_name = "__ALL__"
    op = row.operator("tsg_mat.filter_tag", text="Untagged", depress=scene.tsg_mat_active_tag == "__UNTAGGED__")
    op.tag_name = "__UNTAGGED__"
    row.operator("tsg_mat.filter_menu", text="Tags", icon='DOWNARROW_HLT')

    row = layout.row(align=True)
    row.operator("tsg_mat.add_tag", text="New Tag", icon='ADD')
    row.operator("tsg_mat.remove_tag", text="Remove Active", icon='REMOVE')
    active = scene.tsg_mat_active_tag
    if active not in {"", "__ALL__", "__UNTAGGED__"}:
        layout.label(text=f"Active filter: {active}", icon='TAG')
    if tags:
        layout.label(text=f"{len(tags)} custom tag(s)", icon='INFO')


def _draw_card(cell, mat, selected, state):
    icon_id = get_preview_icon_id(mat)
    if icon_id:
        cell.template_icon(icon_value=icon_id, scale=5.0)
    else:
        box = cell.box()
        box.scale_y = 3.8
        box.label(text="", icon='MATERIAL')

    row = cell.row(align=True)
    op = row.operator("tsg_mat.toggle_select", text=mat.name, depress=selected)
    op.material_name = mat.name
    op = row.operator("tsg_mat.card_menu", text="", icon='DOWNARROW_HLT')
    op.material_name = mat.name

    tag = get_material_tag(mat)
    status_row = cell.row(align=True)
    op = status_row.operator("tsg_mat.tag_menu", text=tag or "No tag", icon='TAG')
    op.material_name = mat.name
    if state == 'MISSING':
        status_row.label(text="Missing", icon='ERROR')
    elif state == 'STALE':
        status_row.label(text="Changed", icon='FILE_REFRESH')


def draw_materials(layout, context, popup=False):
    scene = context.scene
    cache = load_cache()
    row = layout.row(align=True)
    row.operator("tsg_mat.create", text="New", icon='ADD')
    row.operator("tsg_mat.pick", text="Pick", icon='EYEDROPPER')
    if not popup:
        row.operator("tsg_mat.show_popup", text="Popup", icon='WINDOW')

    row = layout.row(align=True)
    row.prop(scene, "tsg_mat_search", text="", icon='VIEWZOOM')
    row.prop(scene, "tsg_mat_isolate", text="Isolate", toggle=True)
    if scene.tsg_mat_selected:
        row.operator("tsg_mat.clear_selection", text=f"Clear ({len(scene.tsg_mat_selected)})", icon='X')

    mats = material_list(context)
    selected = selected_names(scene)
    states = {}
    ready = stale = missing = 0
    for mat in mats:
        state = preview_state(mat, cache=cache)
        states[mat.name] = state
        if state == 'READY': ready += 1
        elif state == 'STALE': stale += 1
        else: missing += 1

    layout.label(text=f"{len(mats)} materials | Ready {ready} | Changed {stale} | Missing {missing}")
    if not mats:
        layout.box().label(text="No materials match the current filter", icon='INFO')
        return

    columns = 4 if popup else 2
    grid = layout.grid_flow(row_major=True, columns=columns, even_columns=True, even_rows=False)
    for mat in mats[:80]:
        _draw_card(grid.column(align=True), mat, mat.name in selected, states[mat.name])
    if len(mats) > 80:
        layout.label(text=f"Showing first 80 of {len(mats)}. Use Search/Tags to filter.", icon='INFO')


def draw_actions(layout, context):
    selected = selected_names(context.scene)
    row = layout.row(align=True)
    row.operator("tsg_mat.assign", text="Assign", icon='CHECKMARK')
    row.operator("tsg_mat.clear_materials", text="Clear Materials", icon='X')
    row = layout.row(align=True)
    row.operator("tsg_mat.select_objects", text="Select Objects", icon='RESTRICT_SELECT_OFF')
    if len(selected) == 1:
        name = next(iter(selected))
        op = row.operator("tsg_mat.edit_shader", text="Shader", icon='NODE_MATERIAL')
        op.material_name = name

    row = layout.row(align=True)
    row.operator("tsg_mat.select_unused", text="Select Unused", icon='CHECKBOX_HLT')
    sub = row.row(align=True)
    sub.alert = True
    sub.operator("tsg_mat.delete_selected_unused", text="Delete Unused", icon='TRASH')


def draw_previews(layout, context):
    scene = context.scene
    cache = load_cache()
    mats = material_list(context)
    changed = sum(preview_state(m, cache=cache) != 'READY' for m in mats)
    row = layout.row(align=True)
    row.operator("tsg_mat.update_previews", text=f"Update Changed ({changed})", icon='FILE_REFRESH')
    row.operator("tsg_mat.update_selected_previews", text="Selected", icon='RENDER_STILL')
    op = layout.operator("tsg_mat.update_previews", text="Rebuild All", icon='RECOVER_LAST')
    op.force_all = True
    row = layout.row(align=True)
    row.prop(scene, "tsg_mat_resolution", text="Size")
    row.prop(scene, "tsg_mat_samples", text="Samples")
    row = layout.row(align=True)
    row.prop(scene, "tsg_mat_preview_mode", text="Mode")
    if scene.tsg_mat_preview_mode != 'MANUAL':
        row.prop(scene, "tsg_mat_check_interval", text="Minutes")
    layout.label(text="Detect mode checks only; Auto Render can use Cycles periodically.", icon='INFO')


def _draw_popup_section(layout, scene, prop_name, label, icon, draw_fn, context):
    box = layout.box()
    row = box.row(align=True)
    is_open = getattr(scene, prop_name)
    row.prop(
        scene, prop_name, text="",
        icon='TRIA_DOWN' if is_open else 'TRIA_RIGHT',
        emboss=False,
    )
    row.label(text=label, icon=icon)
    if is_open:
        draw_fn(box, context)


def draw_material_manager(layout, context, popup=False):
    if popup:
        scene = context.scene
        _draw_popup_section(
            layout, scene, "tsg_mat_popup_materials", "Materials", 'MATERIAL',
            lambda box, ctx: draw_materials(box, ctx, popup=True), context
        )
        _draw_popup_section(
            layout, scene, "tsg_mat_popup_tags", "Tags & Filters", 'TAG',
            draw_tags, context
        )
        _draw_popup_section(
            layout, scene, "tsg_mat_popup_actions", "Actions & Cleanup", 'TOOL_SETTINGS',
            draw_actions, context
        )
        _draw_popup_section(
            layout, scene, "tsg_mat_popup_previews", "Preview Cache", 'RENDER_STILL',
            draw_previews, context
        )
    else:
        draw_materials(layout, context, popup=False)


class TSGMAT_OT_show_popup(Operator):
    bl_idname = "tsg_mat.show_popup"
    bl_label = "TSG Mat Popup"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=700)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        self.layout.label(text="TSG Mat", icon='MATERIAL')
        draw_material_manager(self.layout, context, popup=True)


def _quick_materials(context):
    active_tag = context.scene.tsg_mat_active_tag
    result = []
    for mat in bpy.data.materials:
        tag = get_material_tag(mat)
        if active_tag == "__UNTAGGED__" and tag:
            continue
        if active_tag not in {"", "__ALL__", "__UNTAGGED__"} and tag != active_tag:
            continue
        result.append(mat)
    return result


def draw_quick_popup(layout, context):
    scene = context.scene
    row = layout.row(align=True)
    op = row.operator("tsg_mat.filter_tag", text="All", depress=scene.tsg_mat_active_tag in {"", "__ALL__"})
    op.tag_name = "__ALL__"
    op = row.operator("tsg_mat.filter_tag", text="Untagged", depress=scene.tsg_mat_active_tag == "__UNTAGGED__")
    op.tag_name = "__UNTAGGED__"
    row.operator("tsg_mat.filter_menu", text="Tags", icon='DOWNARROW_HLT')

    active = scene.tsg_mat_active_tag
    label = "All" if active in {"", "__ALL__"} else ("Untagged" if active == "__UNTAGGED__" else active)
    layout.label(text=f"Filter: {label}", icon='TAG')

    mats = _quick_materials(context)
    if not mats:
        layout.box().label(text="No materials in this tag", icon='INFO')
    else:
        # Quick popup is intentionally a vertical material picker: one larger
        # material button per row is easier to scan and hit with the mouse.
        for mat in mats[:90]:
            box = layout.box()
            row = box.row(align=True)
            row.scale_y = 1.45
            icon_id = get_preview_icon_id(mat)
            op = row.operator("tsg_mat.quick_assign", text=mat.name, icon_value=icon_id if icon_id else 0)
            op.material_name = mat.name
        if len(mats) > 90:
            layout.label(text=f"Showing first 90 of {len(mats)}", icon='INFO')

    layout.separator()
    layout.operator("tsg_mat.clear_materials", text="Clear Materials", icon='X')


class TSGMAT_OT_show_quick_popup(Operator):
    bl_idname = "tsg_mat.show_quick_popup"
    bl_label = "TSG Mat Quick Popup"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=520)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        draw_quick_popup(self.layout, context)


class TSGMAT_PT_root(Panel):
    bl_label = "TSG Mat"
    bl_idname = "TSGMAT_PT_root"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG Mat'

    def draw(self, context):
        row = self.layout.row(align=True)
        row.label(text="Material workflow", icon='MATERIAL')
        row.operator("tsg_mat.show_popup", text="", icon='WINDOW')
        row.operator("tsg_mat.show_quick_popup", text="", icon='MATERIAL')


class _TSGMAT_ChildPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'TSG Mat'
    bl_parent_id = "TSGMAT_PT_root"
    bl_options = {'DEFAULT_CLOSED'}


class TSGMAT_PT_materials(_TSGMAT_ChildPanel, Panel):
    bl_label = "Materials"
    bl_idname = "TSGMAT_PT_materials"
    bl_options = set()
    def draw(self, context): draw_materials(self.layout, context)


class TSGMAT_PT_tags(_TSGMAT_ChildPanel, Panel):
    bl_label = "Tags & Filters"
    bl_idname = "TSGMAT_PT_tags"
    def draw(self, context): draw_tags(self.layout, context)


class TSGMAT_PT_actions(_TSGMAT_ChildPanel, Panel):
    bl_label = "Actions & Cleanup"
    bl_idname = "TSGMAT_PT_actions"
    def draw(self, context): draw_actions(self.layout, context)


class TSGMAT_PT_previews(_TSGMAT_ChildPanel, Panel):
    bl_label = "Preview Cache"
    bl_idname = "TSGMAT_PT_previews"
    def draw(self, context): draw_previews(self.layout, context)


CLASSES = (
    TSGMAT_OT_show_popup,
    TSGMAT_OT_show_quick_popup,
    TSGMAT_PT_root,
    TSGMAT_PT_materials,
    TSGMAT_PT_tags,
    TSGMAT_PT_actions,
    TSGMAT_PT_previews,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
