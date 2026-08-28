from __future__ import annotations

import json
import os
import uuid

import bpy

METADATA_FILENAME = "color_presets.json"


def get_storage_dir():
    path = bpy.utils.user_resource('CONFIG', path=os.path.join('TSG', 'vertex_color'), create=True)
    if not path:
        path = os.path.join(os.path.expanduser('~'), '.tsg', 'vertex_color')
        os.makedirs(path, exist_ok=True)
    return path


def get_metadata_path():
    return os.path.join(get_storage_dir(), METADATA_FILENAME)


def _default_data():
    return {"version": 1, "active_id": "", "presets": []}


def load_data():
    path = get_metadata_path()
    if not os.path.isfile(path):
        return _default_data()
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            return _default_data()
        presets = data.get('presets', [])
        if not isinstance(presets, list):
            presets = []
        clean = []
        for item in presets:
            if not isinstance(item, dict):
                continue
            color = item.get('color', [1.0, 0.0, 0.0, 1.0])
            if not isinstance(color, (list, tuple)) or len(color) != 4:
                color = [1.0, 0.0, 0.0, 1.0]
            clean.append({
                'id': str(item.get('id') or uuid.uuid4()),
                'name': str(item.get('name') or 'ID Color'),
                'color': [max(0.0, min(1.0, float(v))) for v in color],
            })
        return {
            'version': 1,
            'active_id': str(data.get('active_id') or ''),
            'presets': clean,
        }
    except Exception:
        return _default_data()


def save_data(data):
    os.makedirs(get_storage_dir(), exist_ok=True)
    path = get_metadata_path()
    temp = path + '.tmp'
    with open(temp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
    os.replace(temp, path)


def create_preset(name, color):
    data = load_data()
    preset_id = str(uuid.uuid4())
    data['presets'].append({
        'id': preset_id,
        'name': name.strip() or 'ID Color',
        'color': [float(v) for v in color],
    })
    data['active_id'] = preset_id
    save_data(data)
    return preset_id


def rename_preset(preset_id, new_name):
    data = load_data()
    for item in data['presets']:
        if item['id'] == preset_id:
            item['name'] = new_name.strip() or item['name']
            save_data(data)
            return True
    return False


def update_preset_color(preset_id, color):
    data = load_data()
    for item in data['presets']:
        if item['id'] == preset_id:
            item['color'] = [float(v) for v in color]
            save_data(data)
            return True
    return False


def delete_preset(preset_id):
    data = load_data()
    before = len(data['presets'])
    data['presets'] = [item for item in data['presets'] if item['id'] != preset_id]
    if len(data['presets']) == before:
        return False
    if data.get('active_id') == preset_id:
        data['active_id'] = data['presets'][0]['id'] if data['presets'] else ''
    save_data(data)
    return True


def set_active(preset_id):
    data = load_data()
    data['active_id'] = preset_id
    save_data(data)
