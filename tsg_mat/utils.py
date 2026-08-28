import hashlib
import json
import os
import uuid

import bpy

from ..utils import get_data_dir

CACHE_VERSION = 1
CACHE_DIRNAME = "material_previews"
CACHE_FILENAME = "cache.json"
UUID_KEY = "tsg_mat_uuid"
TAG_KEY = "tsg_mat_tag"


def cache_dir():
    path = os.path.join(get_data_dir(), CACHE_DIRNAME)
    os.makedirs(path, exist_ok=True)
    return path


def cache_path():
    return os.path.join(cache_dir(), CACHE_FILENAME)


def default_cache():
    return {"version": CACHE_VERSION, "tags": [], "materials": {}}


def load_cache():
    path = cache_path()
    if not os.path.isfile(path):
        return default_cache()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return default_cache()
    if not isinstance(data, dict):
        return default_cache()
    data.setdefault("version", CACHE_VERSION)
    data.setdefault("tags", [])
    data.setdefault("materials", {})
    if not isinstance(data["tags"], list):
        data["tags"] = []
    if not isinstance(data["materials"], dict):
        data["materials"] = {}
    return data


def save_cache(data):
    path = cache_path()
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def get_material_uuid(mat):
    """Return a stable material cache key without modifying the material.

    UI draw callbacks in Blender 5.0 are read-only for ID datablocks, so this
    function must never create custom properties. Local materials without an
    assigned UUID intentionally return an empty string until an operator or
    preview-render action initializes them.
    """
    if not mat:
        return ""
    value = mat.get(UUID_KEY)
    if value:
        return str(value)
    if mat.library:
        lib = mat.library.filepath if mat.library else ""
        return "linked-" + hashlib.sha1(f"{lib}|{mat.name_full}".encode("utf-8")).hexdigest()
    return ""


def ensure_material_uuid(mat):
    """Create/fix a UUID for a local material from a writable operator context."""
    if not mat:
        return ""
    if mat.library:
        return get_material_uuid(mat)

    value = mat.get(UUID_KEY)
    if value:
        duplicate = next((other for other in bpy.data.materials
                          if other != mat and other.get(UUID_KEY) == value), None)
        if duplicate is None:
            return str(value)

    value = str(uuid.uuid4())
    mat[UUID_KEY] = value
    return value


def get_material_tag(mat):
    return str(mat.get(TAG_KEY, ""))


def set_material_tag(mat, tag):
    if mat.library:
        return False
    if tag:
        mat[TAG_KEY] = tag
    elif TAG_KEY in mat:
        del mat[TAG_KEY]
    return True


def material_is_supported(mat):
    return mat is not None and not getattr(mat, "is_grease_pencil", False)


def _serialise_value(value):
    if hasattr(value, "to_tuple"):
        try:
            return tuple(round(float(v), 7) for v in value.to_tuple())
        except Exception:
            pass
    if isinstance(value, (tuple, list)):
        try:
            return tuple(round(float(v), 7) if isinstance(v, (int, float)) else str(v) for v in value)
        except Exception:
            return str(value)
    if isinstance(value, float):
        return round(value, 7)
    if isinstance(value, (int, bool, str)) or value is None:
        return value
    return str(value)


def material_hash(mat):
    payload = [bool(mat.use_nodes)]
    if not mat.use_nodes or not mat.node_tree:
        payload.extend([
            _serialise_value(getattr(mat, "diffuse_color", None)),
            _serialise_value(getattr(mat, "metallic", None)),
            _serialise_value(getattr(mat, "roughness", None)),
        ])
    else:
        nt = mat.node_tree
        for node in sorted(nt.nodes, key=lambda n: (n.bl_idname, n.name)):
            item = [node.bl_idname, node.name, bool(node.mute)]
            if getattr(node, "node_tree", None):
                item.append(("group", node.node_tree.name_full))
            image = getattr(node, "image", None)
            if image:
                abs_path = bpy.path.abspath(image.filepath) if image.filepath else ""
                try:
                    mtime = os.path.getmtime(abs_path) if abs_path and os.path.isfile(abs_path) else None
                except OSError:
                    mtime = None
                item.append(("image", image.name_full, abs_path, mtime, image.source))
                try:
                    item.append(("colorspace", image.colorspace_settings.name))
                except Exception:
                    pass
            for socket in node.inputs:
                if not socket.is_linked and hasattr(socket, "default_value"):
                    item.append((socket.identifier, _serialise_value(socket.default_value)))
            payload.append(item)
        links = [(link.from_node.name, link.from_socket.identifier,
                  link.to_node.name, link.to_socket.identifier) for link in nt.links]
        payload.append(sorted(links))

    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def preview_filepath(mat, ensure=False):
    uid = ensure_material_uuid(mat) if ensure else get_material_uuid(mat)
    if not uid:
        return ""
    return os.path.join(cache_dir(), f"{uid}.png")


def selected_names(scene):
    return {item.name for item in scene.tsg_mat_selected}


def set_selected_names(scene, names):
    scene.tsg_mat_selected.clear()
    for name in sorted(set(names)):
        if bpy.data.materials.get(name):
            item = scene.tsg_mat_selected.add()
            item.name = name


def redraw_view3d():
    wm = getattr(bpy.context, "window_manager", None)
    if not wm:
        return
    for window in wm.windows:
        if not window.screen:
            continue
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def material_list(context):
    scene = context.scene
    search = scene.tsg_mat_search.strip().lower()
    active_tag = scene.tsg_mat_active_tag
    selected = selected_names(scene)
    result = []
    for mat in bpy.data.materials:
        if not material_is_supported(mat):
            continue
        if search and search not in mat.name.lower():
            continue
        if active_tag == "__UNTAGGED__" and get_material_tag(mat):
            continue
        if active_tag not in {"", "__ALL__", "__UNTAGGED__"} and get_material_tag(mat) != active_tag:
            continue
        if scene.tsg_mat_isolate and selected and mat.name not in selected:
            continue
        result.append(mat)
    return result
