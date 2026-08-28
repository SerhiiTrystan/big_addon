import os
from datetime import datetime

import bpy
import bpy.utils.previews

from .utils import (
    get_material_uuid, ensure_material_uuid, load_cache, save_cache, material_hash, preview_filepath,
    redraw_view3d, material_is_supported,
)

PREVIEW_SCENE_NAME = ".TSG_MAT_PREVIEW"
_preview_collection = None
_timer_registered = False


def reset_preview_collection():
    global _preview_collection
    if _preview_collection is not None:
        try:
            bpy.utils.previews.remove(_preview_collection)
        except Exception:
            pass
    _preview_collection = bpy.utils.previews.new()


def get_preview_icon_id(mat):
    global _preview_collection
    if _preview_collection is None:
        reset_preview_collection()
    key = get_material_uuid(mat)
    if not key:
        return 0
    path = preview_filepath(mat)
    if not path or not os.path.isfile(path):
        return 0
    try:
        if key not in _preview_collection:
            _preview_collection.load(key, path, 'IMAGE')
        return _preview_collection[key].icon_id
    except Exception:
        return 0


def cache_entry(mat, cache=None):
    cache = cache or load_cache()
    uid = get_material_uuid(mat)
    if not uid:
        return {}
    return cache.get("materials", {}).get(uid, {})


def preview_state(mat, cache=None, current_hash=None):
    cache = cache or load_cache()
    entry = cache_entry(mat, cache)
    path = preview_filepath(mat)
    if not entry or not path or not os.path.isfile(path):
        return 'MISSING'
    current_hash = current_hash or material_hash(mat)
    if entry.get("hash") != current_hash:
        return 'STALE'
    return 'READY'

def _create_preview_scene(settings):
    # Remove stale temporary scene from an interrupted previous job.
    old = bpy.data.scenes.get(PREVIEW_SCENE_NAME)
    if old:
        bpy.data.scenes.remove(old, do_unlink=True)

    scene = bpy.data.scenes.new(PREVIEW_SCENE_NAME)
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x = settings.tsg_mat_resolution
    scene.render.resolution_y = settings.tsg_mat_resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = False
    try:
        scene.cycles.samples = settings.tsg_mat_samples
        scene.cycles.use_denoising = True
    except Exception:
        pass

    world = bpy.data.worlds.new(PREVIEW_SCENE_NAME + "_World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.055, 0.055, 0.055, 1.0)
        bg.inputs[1].default_value = 0.18
    scene.world = world

    return scene


def _add_area_light(scene, name, location, energy, size):
    data = bpy.data.lights.new(name, type='AREA')
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    # Point down roughly toward origin.
    direction = -obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return obj


def _build_preview_rig(context, scene):
    window = context.window
    old_scene = window.scene if window else None
    if window:
        window.scene = scene
    try:
        # The plane provides regular UV coordinates for Image Texture materials,
        # including TGA files, without distorting the source artwork.
        bpy.ops.mesh.primitive_plane_add(size=2.4, location=(0, 0, 0))
        preview_object = context.active_object
        preview_object.name = PREVIEW_SCENE_NAME + "_Plane"

        bpy.ops.object.camera_add(location=(0.0, 0.0, 3.0))
        camera = context.active_object
        camera.name = PREVIEW_SCENE_NAME + "_Camera"
        camera.data.type = 'ORTHO'
        camera.data.ortho_scale = 2.6
        # A default camera faces along local -Z, directly toward the plane.
        camera.rotation_euler = (0.0, 0.0, 0.0)
        scene.camera = camera

        _add_area_light(scene, PREVIEW_SCENE_NAME + "_Key", (-1.5, -1.5, 3.0), 260, 3.0)
        _add_area_light(scene, PREVIEW_SCENE_NAME + "_Fill", (1.5, -0.5, 2.0), 120, 3.0)
        return preview_object
    finally:
        if window and old_scene:
            window.scene = old_scene


def material_uses_connected_alpha(mat):
    if not mat or not mat.use_nodes or not mat.node_tree:
        return False

    for node in mat.node_tree.nodes:
        if not any(output.type == 'SHADER' for output in node.outputs):
            continue
        alpha_input = node.inputs.get("Alpha")
        if alpha_input and alpha_input.is_linked:
            return True
    return False


def _render_material(context, scene, preview_object, mat, filepath):
    window = context.window
    old_scene = window.scene if window else None
    try:
        if window:
            window.scene = scene
        preview_object.data.materials.clear()
        preview_object.data.materials.append(mat)
        scene.render.film_transparent = material_uses_connected_alpha(mat)
        scene.render.filepath = filepath
        bpy.ops.render.render(write_still=True)
    finally:
        preview_object.data.materials.clear()
        if window and old_scene:
            window.scene = old_scene


def render_previews(context, materials, force=False, operator=None):
    if not materials:
        return 0, 0
    cache = load_cache()
    scene = None
    rendered = 0
    skipped = 0
    try:
        scene = _create_preview_scene(context.scene)
        preview_object = _build_preview_rig(context, scene)
        for index, mat in enumerate(materials, 1):
            uid = ensure_material_uuid(mat)
            current = material_hash(mat)
            entry = cache.get("materials", {}).get(uid, {})
            path = preview_filepath(mat, ensure=True)
            if not force and entry.get("hash") == current and os.path.isfile(path):
                skipped += 1
                continue
            if operator:
                operator.report({'INFO'}, f"TSG Mat preview {index}/{len(materials)}: {mat.name}")
            _render_material(context, scene, preview_object, mat, path)
            cache["materials"][uid] = {
                "name": mat.name_full,
                "hash": current,
                "preview": os.path.basename(path),
                "rendered_at": datetime.now().isoformat(timespec="seconds"),
            }
            rendered += 1
            save_cache(cache)
    finally:
        if scene and scene.name in bpy.data.scenes:
            world = scene.world
            temp_objects = list(scene.objects)
            temp_data = [getattr(obj, "data", None) for obj in temp_objects]
            bpy.data.scenes.remove(scene, do_unlink=True)
            for obj in temp_objects:
                try:
                    if obj.name in bpy.data.objects:
                        bpy.data.objects.remove(obj, do_unlink=True)
                except Exception:
                    pass
            # Objects do not necessarily delete their mesh/light/camera datablocks.
            for data in temp_data:
                if not data or getattr(data, "users", 1) != 0:
                    continue
                try:
                    if isinstance(data, bpy.types.Mesh):
                        bpy.data.meshes.remove(data)
                    elif isinstance(data, bpy.types.Light):
                        bpy.data.lights.remove(data)
                    elif isinstance(data, bpy.types.Camera):
                        bpy.data.cameras.remove(data)
                except Exception:
                    pass
            if world and world.users == 0:
                bpy.data.worlds.remove(world)
        reset_preview_collection()
        redraw_view3d()
    return rendered, skipped


# -----------------------------------------------------------------------------
# Properties
# -----------------------------------------------------------------------------


def _preview_timer():
    global _timer_registered
    if not hasattr(bpy.types.Scene, "tsg_mat_preview_mode"):
        _timer_registered = False
        return None
    scene = getattr(bpy.context, "scene", None)
    if not scene:
        return 120.0
    interval = max(1.0, float(scene.tsg_mat_check_interval)) * 60.0
    if scene.tsg_mat_preview_mode == 'MANUAL':
        return interval
    redraw_view3d()
    if scene.tsg_mat_preview_mode == 'AUTO':
        cache = load_cache()
        changed = [mat for mat in bpy.data.materials
                   if material_is_supported(mat) and preview_state(mat, cache=cache) != 'READY']
        if changed and bpy.context.window:
            try:
                render_previews(bpy.context, changed, force=False)
            except Exception:
                pass
    return interval


def register_timer():
    global _timer_registered
    if not _timer_registered:
        bpy.app.timers.register(_preview_timer, first_interval=120.0, persistent=True)
        _timer_registered = True


def unregister_timer():
    global _timer_registered
    try:
        if bpy.app.timers.is_registered(_preview_timer):
            bpy.app.timers.unregister(_preview_timer)
    except Exception:
        pass
    _timer_registered = False


def register():
    reset_preview_collection()
    register_timer()


def unregister():
    unregister_timer()
    global _preview_collection
    if _preview_collection is not None:
        try:
            bpy.utils.previews.remove(_preview_collection)
        except Exception:
            pass
        _preview_collection = None
