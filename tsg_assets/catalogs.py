from __future__ import annotations

from pathlib import Path
import uuid

CATALOG_FILENAME = "blender_assets.cats.txt"
HEADER = """# This is an Asset Catalog Definition file for Blender.\n#\n# Empty lines and lines starting with `#` will be ignored.\n# The first non-ignored line should be the version indicator.\n# Subsequent lines are of the format \"CATALOG_UUID:catalog/path/for/assets:simple catalog name\"\n\nVERSION 1\n\n"""


def normalize_catalog_path(path: str) -> str:
    parts = [p.strip() for p in path.replace("\\", "/").split("/") if p.strip()]
    clean = "/".join(parts)
    if not clean:
        return "TSG"
    if ":" in clean:
        raise ValueError("Catalog path cannot contain ':'")
    return clean


def read_catalogs(library_root: str) -> dict[str, str]:
    path = Path(library_root) / CATALOG_FILENAME
    result: dict[str, str] = {}
    if not path.exists():
        return result

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("VERSION"):
            continue
        parts = line.split(":", 2)
        if len(parts) >= 2:
            catalog_uuid, catalog_path = parts[0].strip(), parts[1].strip()
            if catalog_uuid and catalog_path:
                result[catalog_path] = catalog_uuid
    return result


def ensure_catalog(library_root: str, catalog_path: str) -> str:
    root = Path(library_root)
    if not root.exists():
        raise RuntimeError(f"Asset Library folder does not exist: {root}")
    if not root.is_dir():
        raise RuntimeError(f"Asset Library path is not a folder: {root}")
    cdf = root / CATALOG_FILENAME
    catalog_path = normalize_catalog_path(catalog_path)
    catalogs = read_catalogs(library_root)

    if catalog_path in catalogs:
        return catalogs[catalog_path]

    if not cdf.exists():
        cdf.write_text(HEADER, encoding="utf-8")

    catalog_uuid = str(uuid.uuid4())
    simple_name = catalog_path.split("/")[-1]
    with cdf.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(f"{catalog_uuid}:{catalog_path}:{simple_name}\n")
    return catalog_uuid
