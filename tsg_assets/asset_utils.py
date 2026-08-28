from __future__ import annotations

from pathlib import Path
import os
import re
import tempfile
import uuid

import bpy

from .catalogs import ensure_catalog, normalize_catalog_path


TYPE_TAGS = {
    'OBJECT': 'TSG_TYPE_OBJECT',
    'ASSEMBLY': 'TSG_TYPE_ASSEMBLY',
    'DECAL': 'TSG_TYPE_DECAL',
    'MATERIAL': 'TSG_TYPE_MATERIAL',
}


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*]+', '_', name.strip())
    name = re.sub(r'\s+', '_', name)
    return name[:96] or "TSG_Asset"


def sanitize_set_name(name: str) -> str:
    clean = sanitize_filename(name or "Default").strip("._")
    return clean or "Default"


def get_asset_library(context, library_name: str):
    if not library_name or library_name == "__NONE__":
        return None
    for library in context.preferences.filepaths.asset_libraries:
        if library.name == library_name:
            return library
    return None




def resolve_library_root(raw_path: str) -> Path:
    """Resolve and validate a Blender Asset Library root without trying to create it."""
    if not raw_path:
        raise RuntimeError("Selected Asset Library has no path")

    resolved = bpy.path.abspath(raw_path)
    resolved = os.path.expandvars(os.path.expanduser(resolved))
    root = Path(resolved)

    if not root.exists():
        raise RuntimeError(
            f"Asset Library folder does not exist: {root}. "
            "Create/select a writable folder in Preferences > File Paths > Asset Libraries."
        )
    if not root.is_dir():
        raise RuntimeError(f"Asset Library path is not a folder: {root}")

    # Actually test writability; os.access() alone is unreliable on Windows.
    try:
        fd, probe = tempfile.mkstemp(prefix=".tsg_write_test_", dir=str(root))
        os.close(fd)
        os.unlink(probe)
    except OSError as exc:
        raise RuntimeError(
            f"Asset Library is not writable: {root}. "
            "Choose a writable library folder in Preferences > File Paths > Asset Libraries."
        ) from exc

    return root

def make_catalog_path(set_name: str, catalog_path: str) -> str:
    set_name = sanitize_set_name(set_name)
    if catalog_path.strip():
        return normalize_catalog_path(f"{set_name}/{catalog_path}")
    return normalize_catalog_path(set_name)


def add_asset_metadata(id_block, asset_type: str, set_name: str, catalog_uuid: str, user_tags: str, asset_uuid: str):
    id_block.asset_mark()
    metadata = id_block.asset_data
    metadata.catalog_id = catalog_uuid
    metadata.description = f"TSG {asset_type.title()} | Set: {set_name}"

    tags = ["TSG", TYPE_TAGS[asset_type], f"TSG_SET_{sanitize_set_name(set_name).upper()}"]
    tags.extend(tag.strip() for tag in user_tags.split(",") if tag.strip())

    existing = {tag.name for tag in metadata.tags}
    for tag in tags:
        if tag not in existing:
            metadata.tags.new(tag)
            existing.add(tag)

    id_block["tsg_asset_uuid"] = asset_uuid
    id_block["tsg_asset_type"] = asset_type
    id_block["tsg_set"] = sanitize_set_name(set_name)
    try:
        id_block.asset_generate_preview()
    except Exception:
        pass


def remap_internal_object_references(obj_copy, mapping):
    if obj_copy.parent in mapping:
        obj_copy.parent = mapping[obj_copy.parent]

    for constraint in obj_copy.constraints:
        if hasattr(constraint, "target") and constraint.target in mapping:
            constraint.target = mapping[constraint.target]

    for modifier in obj_copy.modifiers:
        # Common object pointer properties across Boolean/Array/Curve/etc.
        for prop_name in ("object", "target", "offset_object", "mirror_object", "origin"):
            if hasattr(modifier, prop_name):
                try:
                    value = getattr(modifier, prop_name)
                    if value in mapping:
                        setattr(modifier, prop_name, mapping[value])
                except (TypeError, AttributeError, ReferenceError):
                    pass

        # Geometry Nodes modifier ID-properties can directly reference objects.
        try:
            for key in modifier.keys():
                value = modifier[key]
                if value in mapping:
                    modifier[key] = mapping[value]
        except Exception:
            pass


def find_external_object_dependencies(objects):
    selected = set(objects)
    external = set()

    for obj in objects:
        if obj.parent and obj.parent not in selected:
            external.add(obj.parent)

        for constraint in obj.constraints:
            target = getattr(constraint, "target", None)
            if target and target not in selected:
                external.add(target)

        for modifier in obj.modifiers:
            for prop_name in ("object", "target", "offset_object", "mirror_object", "origin"):
                target = getattr(modifier, prop_name, None) if hasattr(modifier, prop_name) else None
                if isinstance(target, bpy.types.Object) and target not in selected:
                    external.add(target)
            try:
                for key in modifier.keys():
                    value = modifier[key]
                    if isinstance(value, bpy.types.Object) and value not in selected:
                        external.add(value)
            except Exception:
                pass

    return sorted(external, key=lambda item: item.name.casefold())


def _write_asset_file(filepath: Path, datablock):
    filepath.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(
        str(filepath),
        {datablock},
        path_remap='RELATIVE_ALL',
        fake_user=True,
        compress=True,
    )


def create_asset(context, *, asset_type: str, library_root: str, set_name: str, catalog_path: str,
                 asset_name: str, user_tags: str, source_object=None, source_objects=None, source_material=None):
    asset_uuid = str(uuid.uuid4())
    set_name = sanitize_set_name(set_name)
    library_root = resolve_library_root(library_root)
    full_catalog_path = make_catalog_path(set_name, catalog_path)
    catalog_uuid = ensure_catalog(str(library_root), full_catalog_path)
    folder = library_root / set_name
    filepath = folder / f"{sanitize_filename(asset_name)}_{asset_uuid[:8]}.blend"

    cleanup = []
    root = None

    try:
        if asset_type in {'OBJECT', 'DECAL'}:
            source = source_object or context.active_object
            if source is None:
                raise RuntimeError("No active object")
            root = source.copy()
            root.name = asset_name
            cleanup.append(('OBJECT', root))

        elif asset_type == 'MATERIAL':
            obj = source_object or context.active_object
            source = source_material or (obj.active_material if obj else None)
            if source is None:
                raise RuntimeError("Active object has no active material")
            root = source.copy()
            root.name = asset_name
            cleanup.append(('MATERIAL', root))

        elif asset_type == 'ASSEMBLY':
            sources = list(source_objects) if source_objects is not None else list(context.selected_objects)
            if not sources:
                raise RuntimeError("No selected objects")

            root = bpy.data.collections.new(asset_name)
            cleanup.append(('COLLECTION', root))

            mapping = {}
            for source in sources:
                copy = source.copy()
                mapping[source] = copy
                root.objects.link(copy)
                cleanup.append(('OBJECT', copy))

            for source, copy in mapping.items():
                remap_internal_object_references(copy, mapping)

        else:
            raise RuntimeError(f"Unsupported asset type: {asset_type}")

        add_asset_metadata(root, asset_type, set_name, catalog_uuid, user_tags, asset_uuid)
        _write_asset_file(filepath, root)

    finally:
        # Remove temporary IDs created only for exporting. Original scene data is untouched.
        for kind, datablock in reversed(cleanup):
            try:
                if kind == 'OBJECT' and datablock.name in bpy.data.objects:
                    bpy.data.objects.remove(datablock, do_unlink=True)
                elif kind == 'COLLECTION' and datablock.name in bpy.data.collections:
                    bpy.data.collections.remove(datablock)
                elif kind == 'MATERIAL' and datablock.name in bpy.data.materials:
                    bpy.data.materials.remove(datablock)
            except ReferenceError:
                pass

    return {
        "uuid": asset_uuid,
        "filepath": str(filepath),
        "catalog": full_catalog_path,
        "catalog_uuid": catalog_uuid,
    }
