# TSG Assets MVP 0.1

First working foundation for the TSG asset system.

## What works

- Uses Blender's native Asset Library system as storage.
- Four logical TSG asset types: Object, Assembly, Decal, Material.
- Two-factor classification:
  - **Type** stored as Blender asset tags (`TSG_TYPE_*`).
  - **Set / Folder** stored as both a physical subfolder and a catalog root.
- Optional nested Blender Asset Catalog path.
- User tags.
- Assembly exports multiple selected objects as one Collection Asset.
- Internal parent/modifier/constraint object references are remapped to copied assembly objects where possible.
- External object dependencies are detected and warned about; MVP preserves them to avoid breaking the assembly.
- Asset UUID/type/set custom properties are stored on the exported root datablock.
- Blender's `bpy.data.libraries.write()` stores indirect datablock dependencies (materials, meshes, node groups, etc.).

## Install

1. Blender > Edit > Preferences > Add-ons > Install from Disk.
2. Select `tsg_assets_mvp_0_1_0.zip`.
3. Enable **TSG Assets MVP**.
4. Ensure at least one Asset Library exists in Preferences > File Paths > Asset Libraries.
5. In 3D View open Sidebar (`N`) > **TSG**.

## Current workflow

1. Select an existing Blender Asset Library.
2. Choose TSG Type.
3. Enter a Set / Folder, for example `Vehicles`.
4. Optionally enter nested catalog, for example `Mechanical/Tracks`.
5. Select object(s), or use the active material for Material type.
6. Press **Add to TSG Asset Library**.

The resulting catalog becomes `Vehicles/Mechanical/Tracks`, while the asset also receives a type tag such as `TSG_TYPE_ASSEMBLY`. This is the basis for the future quick browser where Type and Set/Catalog will be independent filters.

## Next planned milestone

- Quick/pie asset browser with thumbnails.
- Independent filters: Type = All/Object/Assembly/Decal/Material and Set/Catalog = All/specific.
- Search across all sets or within a selected set.
- Preview/ghost placement session.
- Dependency include/exclude UI.
- Material deduplication by TSG material ID and fallback fingerprint.
- Edit/update/delete library assets.
