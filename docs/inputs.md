# Preparing source inputs

The standalone app's current input workflow is documented in the [user guide](usage.md#source-files) and [material conversion guide](materials.md). The reviewed Blender workflow below is retained for legacy authoring.

## Reviewed Blender scenes: all three games

Use a `.blend` containing the source armature, original vertex groups, original mesh winding, UVs and image-based materials. Keep wanted highest-detail meshes visible for rendering. Hide lower LODs for presentation, but retain their rig modifiers and LOD metadata so the converter can select them. Disable unwanted variants and props. Do not apply a posed armature to the mesh before converting.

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

The adapter uses the armature with the largest bone count, clears animation playback, resets its pose, and reads active highest-detail meshes plus the selected labelled LOD bound to it. Review files with several unrelated armatures before using them. `mesh_on` and `mesh_off` accept explicit object-name lists. Common `pst_`, `rfl_`, `swd_`, `wpn_` and `weapon_` props are excluded.

## Source LODs

Each roster row accepts these optional settings:

| Field | Default | Behaviour |
| --- | --- | --- |
| `lod_mode` | `"auto"` | Use a usable source LOD, otherwise the existing generated fallback. `"source"` requires one; `"generate"` forces fallback. |
| `source_lod` | `"coarsest"` | Highest source level number with fewer triangles than the high model, or a positive integer selecting a specific level. |
| `source_lod_meshes` | `{}` | Explicit level-to-object-name lists for reviewed Blender files without reliable metadata. |

Level 0 is the highest-detail model. A source lower level must be nonempty and have fewer triangles than that model, including shared accessories. Disabled/tag/collision surfaces are excluded. Unlabelled visible accessories are shared between levels; arbitrary hidden meshes are not guessed to be LODs. An explicitly selected missing or nonreduced level fails. The toolkit exports one low-detail BF2 model, not every original level.

For a reviewed scene without LOD labels:

```json
{
  "lod_mode": "source",
  "source_lod": 1,
  "source_lod_meshes": {
    "0": ["BodyDetailed", "HeadDetailed"],
    "1": ["BodyReduced", "HeadReduced"]
  }
}
```

Add these fields to a complete roster row. Every listed mesh must exist and be bound to the selected armature. A mesh cannot belong to two levels. `mesh_off` and semantic exclusion flags still take precedence.

Alternatively, assign nonnegative integer object properties `PORT_source_lod`, `source_lod` or `lod_level`, or use explicit names such as `body_LOD0` and `body_LOD1`. Existing `SWBH_LOD` properties are recognised too. These labels can identify hidden lower levels; `PORT_export_enabled=false` excludes a surface entirely. For JKA reviewed scenes the original `model_root_<level>` hierarchy or stored surface-name metadata can also identify levels. A bare `_01` character variant suffix is not an LOD label.

The selected source geometry is fitted and its original weight assignments are semantically remapped, limited to three influences, then merged onto BF2's low bone set. Its face connectivity and triangle count are retained. Independent low-LOD textures are included. The conversion log identifies the selected LOD and triangle counts. Detailed source reports are private development data.

Do not end a roster `key` in `_lod<number>` or `_low<number>`. These suffixes are reserved by the native compiler and can change its skin optimisation; the toolkit creates the `_low1` filename itself and rejects such input keys.

The generated fallback remains part-aware decimation at 42% for eligible JKA/Bounty Hunter parts, retaining meshes named for heads, eyes, faces or teeth. GOH fallback retains the full mesh on the low skeleton because uniformly decimating a monolithic face is not an adequate LOD authoring method. Review both silhouette and deformation before shipping.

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

Optional `asset_inventory` metadata can contain a `renderers` list with `object`, `effectiveActive` and `enabled` fields to hide inactive variants. A nonnegative integer `lodLevel` on a renderer identifies its original LOD; enabled lower levels remain eligible even when inactive for the current view. Unity extraction does not always expose LOD metadata, so keep clear LOD names or use a reviewed scene with explicit mesh lists when needed. Shadow meshes and `pilf` meshes are excluded. Original black vertex channels are shader masks and are omitted from the BF2 export. Unity material/shader effects are not reproduced.

GOH hand/fist alternatives can be selected with `--hands ask|source|open|closed` (or the app's GOH hands setting). Both original skinned alternatives must exist in the FBX. Matching source mesh/side/LOD names identify a pair; `hierarchy` and renderer state in the extraction inventory identify its source default. Selection overrides visibility only for that pair, never for disabled parent costumes or unrelated props. Without alternatives, the source geometry is retained.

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

The importer retains active surfaces from every native GLM LOD, applies the selected skin to each, and excludes tags, off surfaces and nodraw surfaces at every level. Lower LODs are hidden for presentation, not discarded. `surfOff` can hide named source surfaces. Its Blender compatibility adaptation validates polygons before assigning loop UVs and avoids custom normals on flagged or invalid caps. Original winding remains intact; a general recalculate-outside operation can break eyes, mouths and cuffs.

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

An optional `aset` supplies an explicit animation-set file when automatic discovery is insufficient. The importer uses its base pose to recover the rig. Its original animated clips are not substituted for BF2 infantry motion. Known descriptor flags `0x00804040`, `0x01004040` and `0x02004040` identify levels 0, 1 and 2 when the BIN contains both high and lower levels. Two-level humanoid models are supported; unrelated lone flags are not treated as a complete LOD set. Other descriptor families fall back to generated lowrez or explicit reviewed mesh lists.

## Bone-map overrides

`porter/profiles.py` contains semantic source-to-BF2 maps. Unmapped fingers and helper joints inherit a mapped ancestor. An optional roster `bone_map` dictionary overrides or extends a game map; use actual source names and `bone_*` target names. Vertices without an inherited binding fail rather than receiving nearest-bone automatic weights.
