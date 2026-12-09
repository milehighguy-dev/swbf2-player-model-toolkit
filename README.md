# SWBF2 Player Model Toolkit

Convert humanoid player models from **Star Wars: Galaxy of Heroes**, **Jedi Academy**, and **Bounty Hunter** into native **Star Wars Battlefront II (2005), PC** assets.

This packages the reusable model-conversion portion of a working mod pipeline. It maps original skin weights onto BF2's human hierarchy, preserves the source character's proportions, and generates custom skeleton-only banks that inherit **stock infantry animations**. A custom skeleton does not require a set of custom movement animations.

**No game models, textures, sounds, extracted archives, stock animation data, SDK executables, or compiled assets are included.** Supply your own local inputs and BF2 Mod Tools installation.

## What it produces

- Full-detail and low-detail native `.msh` models, with anatomical weight remapping and at most three influences per vertex.
- Editable Blender scenes and reusable skeleton templates.
- Source-proportioned full/low skeleton banks, including the stock root/effector hierarchy.
- Foot-bind corrections and measured `SkeletonRootScale` values for ground contact.
- Hand-relative weapon attachment corrections on the shared skeleton, rather than moving the gun muzzle.
- Preserved source winding, UVs and transported corner normals; GOH shader-mask vertex colours are omitted from BF2 diffuse lighting.
- Generated closed, skinned shadow proxies.
- Rig-property fragments for an existing infantry ODF, plus a resource-only native build.
- Checks of CPU/GPU weights, duplicate seam weights, bind matrices, triangle identities/winding, UV orientation and normals.

It does not create a map, install into a game, supply weapons or voices, author combat animations, or reproduce each source engine's shaders. Character-specific kitbashes, Hondo's coat, and the Quarren's facial tentacle addon are separate authoring work and are not applied automatically to unrelated models.

## Requirements

- Windows for the native BF2 compiler stage.
- Python 3.11 or newer for the command line.
- Blender 5.x; tested with Blender 5.2.1. Blender supplies `bpy`, `mathutils` and the FBX importer.
- BF2 PC Mod Tools, including stock `human_0`/`humanlz` animation sources and `ToolsFL/Bin`.
- [SWBF-msh-Blender-IO](https://github.com/Calrissian97/SWBF-msh-Blender-IO). Set `dependencies.msh` to its actual `io_scene_swbf_msh` directory. Tested against version 1.5.0.
- For raw JKA imports: [Jedi Academy Import/Export Tools](https://github.com/mrwonko/Blender-Jedi-Academy-Tools), with its package directory named `jediacademy`. The compatibility adapter was tested with version 2.1.0.
- For raw Bounty Hunter imports: [SWBH Art Tools](https://github.com/milehighguy-dev/swbh-art-tools), as a source checkout, plus your extracted game data hierarchy.

No pip packages are needed for the launcher. Third-party import/export libraries remain external dependencies; this repository does not redistribute them.

## Quick start

1. Clone or download this repository.
2. Copy `examples/config.example.json` to `local.json` in the repository root.
3. Copy `examples/roster.example.json` to `local-roster.json` in the root.
4. In `local.json`, set `roster` to `local-roster.json`, `output` to `output`, and update the Blender, SDK and dependency paths.
5. Edit the roster to include only the models you want. Use either a reviewed source `.blend` or the raw-input fields described in [input preparation](docs/inputs.md).

Paths in the configuration are relative to the configuration file. Model paths are relative to the roster file. Absolute paths also work. The example roster's `../inputs/...` paths assume the roster remains in `examples`; change these to `inputs/...` if you copy it to the root.

```powershell
python toolkit.py --config local.json doctor
python toolkit.py --config local.json convert
python toolkit.py --config local.json compile
python toolkit.py --config local.json validate
```

`doctor` checks the supplied paths. `convert` imports/fits the models, exports MSH and skeleton sources, measures foot contact, writes integration fragments and validates source assets. `compile` runs the native SDK tools and checks their output. `validate` rechecks exported assets and, when present, native output.

All Blender work runs in background processes; an open interactive Blender scene is not replaced. The commands do not launch BF2 or copy anything to its installation.

## Output and integration

```text
output/
  msh/                  Full/low models and textures
  rigs/                 Editable converted Blender scenes
  skeletons/            Bind profiles and reusable Blender templates
  skeleton_banks/       Two-frame, basepose-only MSH sources
  handoff/              ODF property fragments and resource manifest
  req/                  Model request fragments
  compiled/             Native models, textures, ZAF banks and models.lvl
  logs/                 Blender and native compiler logs
  *_validation.json     Validation results
```

Copy a model's `handoff/<key>.properties` into the `[Properties]` section of a suitable existing infantry ODF. Preserve the unit's own class, weapons, sounds and gameplay settings. Load the generated `compiled/models.lvl` before loading units that reference these resources, or include its generated assets in your side's normal build. The bundle contains resources, not playable unit classes or a mission.

Do not add `AnimationName` merely because the skeleton is custom. The generated `SkeletonName` and `SkeletonLowRes` use basepose-only ZAF definitions; default infantry motions remain inherited. The build deliberately excludes generated ZAA motion data.

## Shared profiles and calibration

Models can share a `skeleton_profile` only when their fitted bind matrices agree. Different proportions need a different profile and `skeleton_bank`. The converter stops on an incompatible shared bind rather than silently distorting the next model.

`calibration_profile` selects an existing measured foot/attachment preset: `goh`, `goh_large`, `goh_hondo_gl`, `jka`, or `swbh`. These are starting points measured on particular source families, not proof that every character's boots or hands are correct. See [calibration](docs/calibration.md) before using the output as a finished port.

## Validation and limits

The extracted toolkit has been exercised locally using both reviewed Blender inputs and raw inputs for all three games. Native checks are separate from loading a map and observing a character in BF2; passing them does not certify runtime appearance or gameplay.

GitHub Actions runs the asset-free configuration, UCFB framing and release-content checks. Proprietary test fixtures and their generated output remain local and ignored. See [validation](docs/validation.md) and [troubleshooting](docs/troubleshooting.md).

## Credits and licence

Toolkit code is licensed under **GPL-3.0-or-later**; see [LICENSE](LICENSE). The source games, imported assets, third-party tools and BF2 SDK retain their respective ownership and licences. See [third-party notices](THIRD_PARTY_NOTICES.md).
