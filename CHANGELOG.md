# Changes

## 2.10.1 - 2026-12-11

- Use hyphenated shared/custom skeleton bank IDs. BF2 reserves the first underscore for weapon-animation modes, so underscores inside a skeleton-family name can break mode inheritance. Preserve descriptive names while keeping melee aliases compatible with the native parser.

## 2.10.0 - 2026-12-11

- Bundle nine reusable humanoid skeleton families with full/low basepose sources and precompiled native banks. Match anatomy and attachment/motion compatibility, preserving generic names such as `bf2_jka_skeleton` across character exports.
- Copy compatible banks byte-for-byte and skip skeleton compilation. Keep model-named custom skeletons as the fallback for incompatible rigs or explicit skeleton-name overrides.
- Transport compatible weighted surfaces to the shared bind while retaining source proportions, neutral appearance and native ground contact. Keep family decisions and integration names in the single conversion log.

## 2.9.2 - 2026-12-11

- Fix Windows short/long temporary-path comparisons and runner package imports. Publish verified portable ZIPs and checksums to GitHub Releases for matching version tags.

## 2.9.0 - 2026-12-11

- Export only model/texture sources and options, `munged/`, `skeleton_source/` and one `conversion.log`. Keep all intermediate reports/builds private and remove them automatically. Put full/low `basepose.msh` files under their named skeleton source folders.
- Preserve original texture stems/case wherever possible; use readable suffixes for generated maps or collisions. Give models and compiled skeletons readable inferred names, with an optional common base name and separate model/texture/skeleton overrides in the UI and CLI.
- Normal released conversions no longer run deep developer geometry/material/motion audits or per-run bundle hash scans. Preserve input-format and compiler error handling; retain explicit development checks without exporting report sidecars.


## 2.8.0 - 2026-12-11

- Remove the external BF2 Mod Tools requirement from normal conversion. Track a fixed 179-file reference bundle (7.47 MB) containing stock skeleton/motion and hand references plus the four native PC build utilities, and embed it in the portable executable.
- Remove the SDK field and automatic SDK discovery. Ignore old SDK preferences/environment variables; validate bundled file hashes before conversion. Standalone output validation also uses the bundled motions.
- Retain a hidden explicit developer override for compatibility comparisons. Input models and their source-game dependencies remain user-supplied.
- Automatically remove native compiler staging folders after success or failure while retaining output and compiler logs.


## 2.7.2 - 2026-12-11

- Add the missing Bounty Hunter PC archive step: BunyUtil from Bounty Hunter Mod Loader extracts data.buny/data_1.buny before BIN conversion. Link the verified Nexus Mods download and show extraction instructions in the app and documentation. Keep optional SWBH Blender tools separate from archive extraction.

## 2.7.1 - 2026-12-11

- Add an Extraction tools button with verified upstream GitHub links, grouped by game, and concise source-preparation guidance. Distinguish GOH FBX export from Unity metadata inspection, and optional Bounty Hunter import tools from disc extraction. JKA continues to open ZIP/PK3 inputs directly.
- Include the same links and preparation notes in the portable documentation.

## 2.7.0 - 2026-12-11

- Make input and output the normal app/CLI workflow. Auto-detect the SDK, nearby texture folders, JKA dependencies and saved game locations; keep technical controls under collapsed Advanced options.
- Ask guided yes/no questions for multi-model inputs, existing output folders, missing tools and KOTOR appearance textures. Browse for missing files/folders in the app; prompt for paths in the CLI.
- Accept positional INPUT OUTPUT and --input, compile/validate automatically when available, and support --sources-only. Unattended callers receive structured needs_input questions (exit 2) and can resume with --answer ID=VALUE.
- Apply automatic JKA dependency preparation to direct GLM files as well as ZIP/PK3/folders. Add guided FBX/BIN/MDL folder selection and an optional matching MDX path without changing sources.
- Resolve source dependencies before creating output. Preserve earlier conversions by offering a new child folder. Keep existing rigging, materials, scale fitting and native checks unchanged.

## Unreleased

- Add a prepared-MSH ground-contact helper for migrating existing customized characters without reimporting their geometry. Preserve mesh, material and opaque cloth/collision payloads, original bind worlds and named skin weights while inserting the static ground parent. Animation banks and runtime classes must be rebuilt together by the calling integration.
- Add an asset-free regression for hierarchy/envelope remapping, unchanged geometry and cloth, preserved binds and double-bake rejection.

## 2.4.0 - 2026-12-11

- Add standalone KOTOR I/II PC binary MDL/MDX import. Read node hierarchy, skin palettes/weights, rigid surfaces, normals and UVs without Blender, mathutils or plugins. Preserve duplicate source mesh names using their node identities.
- Decode original TPC diffuse textures internally, including DXT1/DXT5. Retain TXI metadata and expose a Diffuse override for external appearance-table textures in the app and CLI.
- Correct shared low-rig neutral transfer after the KOTOR MSH3JS review exposed detached necks. Transport retained bind axes and solve the blended low skin matrix per vertex for every source format, preserving topology and UVs.
- Add the shared KOTOR humanoid bone map and geometric sole calibration. Use existing skeleton-derived height normalization and native ground bake with no ODF scale overrides.
- Test raw KOTOR I Trandoshan and KOTOR II Duros inputs, native model/skeleton buffers and MSH3JS animation views. Add independent MDL/MDX/TPC fixtures for both PC layouts, skin weights, rigid fallback, UVs, alpha controllers, duplicate node names, malformed files and texture orientation.
- Support self-contained humanoid/NPC models. Separate head/body assembly, console/ASCII MDL and source animation import are not included.

## 2.3.2 - 2026-12-11

- Correct Raven GLM clockwise triangles to the common counterclockwise source convention before exporting right-handed BF2 MSH geometry. The MSH3JS visual review exposed inside-out JKA faces that compiled surface-equality checks could not detect.
- Apply the same format-level correction to every authored GLM LOD. Preserve positions, normals, UVs and skin weights. Add an independent binary GLM fixture that checks outward faces.
- Retain the native ground-offset bake and packed model/skeleton audits from 2.3.1.

## 2.3.1 - 2026-12-11

- Remove `SkeletonRootScale` and `SkeletonRootScaleLowRes` from standalone ODF handoffs. Keep the existing skeleton-derived stock-height policy and Original source height option.
- Bake measured ground contact into a static parent shared by the model skeleton and animation bank at both detail levels. Preserve original mesh arrays and existing bind worlds; stock root-motion deltas are no longer scaled for ground contact.
- Give banks identities derived from their actual bind data to prevent sharing stale or incompatible rigs. Retain the final packed SKEL INFO identity and model-pair audit.
- Match the low-detail soldier animator translation policy: only pelvis and weapon attachment use animated translations.
- Decode packed ZAF binds and CPU/GPU skin data for independent ground, constant-offset and sampled stock-pose checks. Add regressions for unchanged geometry, root motion, hierarchy, helper-channel collapse and cache identity. Runtime verification remains separate.

## 2.2.5 - 2026-12-10

- Extend complete first-person arm extraction to the middle of the upper arm, measured between shoulder and elbow joints. Retain the prior forearm/hand selection so bent distal geometry and wrist-crossing faces cannot be lost at the new cutoff.
- Retain each character's own arm geometry, UVs and materials. Stock arms remain a pose/proportion reference; no stock-geometry replacement or texture-projection prototype is included.
- Withdraw the automatic Quarren/Klatooinian wrist-volume correction in both exporters. Its expansion-only fitting distorted wrists and cuffs. Original-mesh fitting against stock remains unresolved; this update does not claim those two models are visually fixed.
- Add asset-free extraction, handedness, source-preservation and named-preset regressions. Keep the already verified native hierarchy, skeleton identity audit and height handling unchanged.

## 2.2.4 - 2026-12-10

- Identify SKEL resources by their INFO asset name. NAME is a bone-name array, usually starting with DummyRoot, and is not a unique resource identity.
- Add a final packed-model/skeleton audit that rejects duplicate skeleton identities and missing pairs. Run it in native validation and --audit-level.
- Add a regression reproducing the external side-packer collision that replaced multiple unrelated skeletons with one low-detail skeleton. Independent compiled-model checks could not detect damage introduced afterward by that packer.
- The restored export hierarchy remains active. The confirmed corruption in the reported failures was a packing identity collision; the 2.3.0 root-parent path remains withheld pending separate runtime review.

## 2.2.3 - 2026-12-10

- Withdraw the 2.3.0 experimental root-parent bake after in-game reports of severe deformation. Restore the prior native hierarchy, height path and root-scale handoff.
- Compilation and bind-buffer audits did not detect that runtime regression. The root-parent bake is not a supported export path.
- A replacement for ODF scale correction remains under investigation. Existing working exports should retain their root-scale settings.

## 2.2.2 - 2026-12-10

- Add a packed-side skeleton dependency audit and stable ordering helper. A custom skeleton must load before the unit class that refers to it, or BF2 can retain the stock rig.
- Add `--audit-level` and repeatable `--require-bank` CLI options and document the missing-bank symptom.
- Test forward references, already-valid ordering, externally supplied banks, animation parent suffixes and duplicate payload preservation.

## 2.2.1 - 2026-12-10

- Derive stock-height scale from head and ankle joints in the upright infantry bind instead of mesh extrema. Antennas and headwear no longer shrink the body.
- Report skeletal spans explicitly and test that changing mesh height cannot affect the scale factor.
- Preserve the single uniform scale and Original source height option across supported games.

## 2.2.0 - 2026-12-10

- Match stock stormtrooper standing height by default while uniformly preserving source proportions across geometry, full/low skeletons and attachments.
- Add Stock BF2 height / Original source height in the app and `--height stock|original` on the CLI.
- Record height normalization measurements and validate the final height separately from ground-contact root scaling.

## 2.1.1 - 2026-12-10

- Retain authored prefab wrist poses separately from skin binds and check held-weapon wrist twist against the stock grip reference.
- Transport significant authored grip roll through inverse binds without editing source hand geometry or changing animated weapon attachment matrices.
- Add swing/twist and animated attachment invariance regressions.

## 2.1.0 â€” 2026-12-10

- Fix FBX Model parents being overwritten by skin-cluster connections. Resolve authoritative bind matrices before attachment descendants and preserve duplicate prefab rig names separately.
- Use one automatic GOH bone/socket path across actors: source wrist frames, authored weapon sockets, shared native grip conventions and measured sole support. Remove filename-based calibration selection and source-palm fitting.
- Separate actor skin from attached weapons, mixed gun/body surfaces and secondary pet rigs through hierarchy/weights rather than character exceptions.
- Export automatic GOH complete first-person arms using shared frame conventions and bone-length scaling. Keep old named presets opt-in.
- Add independent graph, bind, socket, Euler-order and weapon-filtering regression fixtures. No game assets are included.

## Earlier work â€” 2026-12-10

- Preserve custom weapon grip offsets under stock `hp_weapons` animation by factoring them into a static attachment parent. Match the engine's absolute root/attachment translation rule in previews.
- Add the reviewed GOH wrist seam, inverse-bind, palm weight and low-detail compensation fixes, plus updated Klatooinian, large-body and Gran calibration data.
- Add optional complete first-person arms with fixed anatomical basis conversion, intact wrist-crossing faces, source-hash checks and separate native FPM levels. Retain the accepted local Quarren/Klatooinian wrist-volume correction.
- Extend native skin/surface/triangle checks to optional FPM exports and add asset-free handedness, reference-configuration and attachment-math checks.
- Keep authored source LOD support and the GOH/JKA/Bounty Hunter input adapters. No game assets, audio, private configurations or generated outputs are included.
