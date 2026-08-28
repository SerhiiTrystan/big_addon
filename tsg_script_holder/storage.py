from __future__ import annotations

import json
import os
import uuid

import bpy


METADATA_FILENAME = "scripts.json"


def get_storage_dir():
    path = bpy.utils.user_resource('CONFIG', path=os.path.join('TSG', 'script_holder'), create=True)
    if not path:
        path = os.path.join(os.path.expanduser('~'), '.tsg', 'script_holder')
        os.makedirs(path, exist_ok=True)
    return path


def get_metadata_path():
    return os.path.join(get_storage_dir(), METADATA_FILENAME)


def _default_data():
    return {"version": 1, "scripts": []}


def load_data():
    path = get_metadata_path()
    if not os.path.isfile(path):
        return _default_data()
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            return _default_data()
        scripts = data.get('scripts')
        if not isinstance(scripts, list):
            scripts = []
        data['scripts'] = scripts
        data.setdefault('version', 1)
        return data
    except Exception:
        return _default_data()


def save_data(data):
    os.makedirs(get_storage_dir(), exist_ok=True)
    path = get_metadata_path()
    temp = path + '.tmp'
    with open(temp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
    os.replace(temp, path)


def script_filepath(script_id):
    return os.path.join(get_storage_dir(), f"{script_id}.py")


def get_script(script_id):
    for item in load_data().get('scripts', []):
        if item.get('id') == script_id:
            return item
    return None


def create_script(name):
    script_id = str(uuid.uuid4())
    data = load_data()
    data['scripts'].append({"id": script_id, "name": name})
    save_data(data)
    with open(script_filepath(script_id), 'w', encoding='utf-8') as handle:
        handle.write("# TSG Script Holder\n# Write your Blender Python script here.\n\n")
    return script_id


def rename_script(script_id, new_name):
    data = load_data()
    changed = False
    for item in data.get('scripts', []):
        if item.get('id') == script_id:
            item['name'] = new_name
            changed = True
            break
    if changed:
        save_data(data)
    return changed


def delete_script(script_id):
    data = load_data()
    before = len(data.get('scripts', []))
    data['scripts'] = [item for item in data.get('scripts', []) if item.get('id') != script_id]
    if len(data['scripts']) == before:
        return False
    save_data(data)
    path = script_filepath(script_id)
    if os.path.isfile(path):
        os.remove(path)
    return True


def read_script(script_id):
    path = script_filepath(script_id)
    if not os.path.isfile(path):
        return ""
    with open(path, 'r', encoding='utf-8') as handle:
        return handle.read()


def write_script(script_id, text):
    os.makedirs(get_storage_dir(), exist_ok=True)
    with open(script_filepath(script_id), 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)
