# Preparing source inputs

## Reviewed Blender scenes: all three games

Use a `.blend` containing the source armature, original vertex groups, original mesh winding, UVs and image-based materials. Keep wanted highest-detail meshes visible for rendering. Disable unwanted variants, props and lower LODs. Do not apply a posed armature to the mesh before converting.

```json
{
  "key": "pirate",
  "name": "Pirate",
  "game": "jka",
  "blend": "inputs/pirate.blend",
  "skeleton_profile": "pirate",
  "skeleton_bank": "pp01",
  "calibration_profile": "jka"
}
```

The adapter uses the armature with the largest bone count, clears animation playback, resets its pose, and reads visible meshes bound to it. Review files with several unrelated armatures before using them. `mesh_on` and `mesh_off` accept explicit object-name lists. Common `pst_`, `rfl_`, `swd_`, `wpn_` and `weapon_` props are excluded.

## Galaxy of Heroes: FBX and material metadata

Supply an exported humanoid FBX, original diffuse PNGs, and a JSON map from material names to texture stems. This toolkit starts after bundle/Unity extraction; it does not download mobile game content or include an extraction service.

```json
{
  "key": "goh_pirate",
  "name": "GOH pirate",
  "game": "goh",
  "source": "inputs/goh/character.fbx",
  "texture_root": "inputs/goh/textures",
  "material_profiles": "inputs/goh/material_profiles.json",
  "skeleton_profile": "goh_pirate",
  "skeleton_bank": "pg01",
  "calibration_profile": "goh"
}
```

For example, `{"body_mat": {"mainTexture": "body_diffuse"}}` resolves `body_diffuse.png`. Textures default to the FBX's directory when `texture_root` is omitted. Exported FBX scale defaults to `100`; `fbx_scale` overrides it when a different extraction workflow uses different units.

Optional `asset_inventory` metadata can contain a `renderers` list with `object`, `effectiveActive` and `enabled` fields to hide inactive variants. Shadow meshes and `pilf` meshes are excluded. Original black vertex channels are shader masks and are omitted from the BF2 export. Unity material/shader effects are not reproduced.

## Jedi Academy: GLM, GLA and skin files

Extract your installed game's PK3 contents to a local asset root, retaining `models`, `textures` and related directories. The GLM's requested GLA skeleton, selected `.skin` file and referenced diffuse textures must be available under that root. Treat any downloaded mod's permissions separately.

```json
{
  "key": "jka_mercenary",
  "name": "JKA mercenary",
  "game": "jka",
  "source": "inputs/jka/models/players/weequay/model.glm",
  "asset_root": "inputs/jka",
  "skin": "default",
  "skeleton_profile": "jka_mercenary",
  "skeleton_bank": "pj01",
  "calibration_profile": "jka"
}
```

The importer retains the highest-detail active surfaces and hides tags, off surfaces, nodraw surfaces and lower LODs. `surfOff` can hide named source surfaces. Its Blender compatibility adaptation validates polygons before assigning loop UVs and avoids custom normals on hidden lower-detail caps. Original winding remains intact; a general recalculate-outside operation can break eyes, mouths and cuffs.

The raw adapter resolves diffuse image files, not arbitrary shader programs. A shader without an identifiable image fails with a request for an explicit diffuse assignment; prepare a reviewed Blender scene for such a model.

## Bounty Hunter: BIN and referenced animation data

Keep the extracted game hierarchy, including referenced textures, ATS/ASET files and base ABIN data. Set `swbh_data` to its data root and `dependencies.swbh` to an SWBH Art Tools source checkout.

```json
{
  "key": "bh_thug",
  "name": "BH thug",
  "game": "swbh",
  "source": "inputs/swbh/actors/characters/tatooinearmedthuga/tatooinearmedthuga.bin",
  "skeleton_profile": "bh_thug",
  "skeleton_bank": "pb01",
  "calibration_profile": "swbh"
}
```

An optional `aset` supplies an explicit animation-set file when automatic discovery is insufficient. The importer uses its base pose to recover the rig. Its original animated clips are not substituted for BF2 infantry motion. Proven lower-detail descriptor flags are hidden before conversion.

## Bone-map overrides

`porter/profiles.py` contains semantic source-to-BF2 maps. Unmapped fingers and helper joints inherit a mapped ancestor. An optional roster `bone_map` dictionary overrides or extends a game map; use actual source names and `bone_*` target names. Vertices without an inherited binding fail rather than receiving nearest-bone automatic weights.
