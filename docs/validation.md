# Validation

Standalone material checks are described in [material conversion](materials.md). They verify MSH material round trips, source shader metadata, separate opacity/gloss/emission masks, normal encodings, six-face cubemaps and final native shader flags/texture dependencies. Local native probes and four-game portable-app conversions complement the asset-free test suite; Three.js previews approximate lighting and do not establish exact runtime shader appearance.

## Local checks with owned game data

`convert` validates source winding while fitting, exports a maximum of three normalised influences per vertex, and writes `source_validation.json`. This verifies names, required bones, finite positions, texture dependencies, valid triangle indices and basepose-only banks.

`compile` invokes the installed PC ModelMunge and TextureMunge tools, plus ZenAsset and binmunge for skeleton ZAF data. It checks process exit codes and native error summaries, then writes a resource-only UCFB bundle. It does not create a mission or class.

The native audits check:

- Skin influence indices resolved through the scene, skeleton and per-segment bone palettes.
- CPU and GPU packed weights, including their D3DCOLOR R/G/B index layout.
- Conflicting weights at duplicate seam vertices.
- Native positions, UVs with Direct3D's V convention, and corner normals.
- Rigid one-bone and blended three-influence buffer layouts. Rigid native vertices and normals are transformed from bone-local space before surface comparison.
- Every source triangle's identity and winding against native triangle strips.
- Native bind matrices against the custom full/low skeleton profiles.

Checks of source geometry and checks of compiled data are separate from a successful BF2 load, spawn, movement test or visual review.

## Extraction smoke tests

During packaging, local examples from all three games were converted from reviewed Blender scenes. The six resulting full/low models were compiled and passed the native audits. The raw FBX, GLM and BIN import paths were also exercised using local inputs. No fixtures, proprietary bytes, output models or personal configuration files are distributed in this repository.

Source-LOD testing includes a JKA Weequay GLM (3,089 high triangles, 469 in its coarsest authored LOD) and a Bounty Hunter Outland thug BIN (1,016 high, 254 authored low). Both selected levels retain their triangle counts through export and native compilation. A local GOH sample has no source LOD metadata and exercises fallback instead; a separate locally authored GOH Blender fixture exercises the labelled-LOD route. That fixture is not evidence of original GOH game LODs.

## Asset-free checks

```powershell
python -m unittest discover -s tests -v
python tools/audit_release.py
```

An optional asset-free Blender integration check also verifies evaluated import hierarchy scales, prepared-scene variant/tag exclusions and source LOD selection:

```powershell
blender -b --factory-startup --python-exit-code 1 --python tools/smoke_blender_adapter.py
blender -b --factory-startup --python-exit-code 1 --python tools/smoke_attachment_math.py
```

The unit tests exercise configuration path resolution and rejection of ambiguous inputs, unsupported games, unsafe names, duplicate keys and conflicting skeleton banks, plus deterministic source LOD selection, fallback, exclusions, explicit mesh lists, metadata classification, native skin-buffer layouts, UCFB alignment, repeated tags and malformed containers. The release audit reads only tracked files and rejects game-asset file types, local input/output folders, personal absolute paths and common credential patterns. These checks run in GitHub Actions without Blender or any game files.

The updated local checks also cover GOH large-body and Klatooinian wrist calibrations and the separate JKA Gran profile. Complete-arm exports were checked on six accepted pirate third-person sources; four reproduced their MSH byte-for-byte, while Gran and Rodian retained identical triangles, UVs and named weights with position differences below 0.000001 metres. Freshly converted calibrated fixtures, including their optional FPM models, passed native CPU/GPU weights, seam, surface, triangle and bind audits. All fixtures remain local and ignored.

Asset-free tests reject mirrored calibration matrices, nonpositive hand scales, unknown first-person presets and missing stock references. The Blender math check verifies static grip offsets survive several absolute attachment animation transforms and that palm cleanup stays inside the intended arm/hand transition. These checks do not replace runtime inspection of new proportions or weapon grips.
