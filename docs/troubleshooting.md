# Troubleshooting

## Bundled references or tools are missing

Use the complete portable package. BF2 skeletons, fitting/validation motions, hand references and native build utilities are bundled; a Mod Tools installation is not needed and old SDK preferences are ignored. If a bundled-file integrity check fails, re-extract the package. `--self-test` checks the reference manifest as well as the converter runtime.

The importer-module sections below describe the archived Blender workflow, not standalone setup.


## Missing importer modules

Set `dependencies.msh` to the actual `io_scene_swbf_msh` package directory, `dependencies.jka` to the actual `jediacademy` package directory, and `dependencies.swbh` to the SWBH Art Tools repository containing `swbh_character_rig.py`. The launcher adds their parent/module directories to Blender's import path. The toolkit does not install third-party plugins automatically.

## JKA importer version differences

The raw JKA adapter includes a narrow source-method adaptation tested with importer version 2.1.0. It depends on that method's structure and may reject an incompatible importer revision. Use the tested importer or import/review the character in Blender and provide that `.blend`. Do not suppress an import failure and export partial surfaces.

## A model has unusual proportions or missing bone names

Check `porter/profiles.py`, your source rig and its vertex groups. A semantic ancestor fallback cannot supply a required head, hand, foot or neck joint that does not exist. Nonhumanoids and creatures need their own authored rigs. Models with different bind proportions should not share one profile.

## Feet or weapons still look wrong

See [calibration](calibration.md). Calibration presets are measured starting values. Ground-height scaling cannot correct an angled sole, and moving a muzzle cannot correct a hand attachment.

## Native compiler cannot start

On some Windows setups the old SDK executables fail before reading input, including an `Illegal System DLL Relocation` startup error. This is distinct from errors in an MSH. Try running the command from a normal local PowerShell session with the bundled utilities and short temporary paths. Do not patch system DLLs or disable persistent security settings. If your execution host restricts legacy compiler startup, use its supported local-execution approval mechanism.

## Compiler warnings

The soldier exports intentionally use native soldier collision instead of static mesh collision, so the old compiler can report a no-collision warning. A split-catalog warning also occurs on some character meshes. The toolkit does not treat warnings alone as successful geometry: the subsequent triangle, winding and skin-buffer audits must still pass. Any native error aborts the build.

## Shader appearance differs from the source game

The exported textures use BF2 materials. Unity mask/matcap channels, JKA shader programs and Bounty Hunter lighting are not reproduced wholesale. Prepare transparent or special surfaces in a reviewed Blender input and inspect the native result.

## Integration

The generated `models.lvl` is a resource bundle. Load it before the side/unit that refers to its geometry and skeleton banks, or integrate the resources through your side's usual munging setup. Add the generated rig properties to a complete infantry ODF with working weapons and sounds. The toolkit deliberately does not replace your mission, localization or installed addon.

## Custom skeleton falls back to stock despite matching bind data

Check the fresh game log for `missing animation bank` and `missing lowres animation bank`. BF2 resolves `SkeletonName` and `SkeletonLowRes` while reading the unit class. Packing a valid custom `zaf_` bank after the referring `entc` class is too late: the unit can retain the stock skeleton. That can sink a source-proportioned head into its collar even when mesh and bank bind matrices agree exactly.

Put the full/low skeleton resources before every referring unit class. When editing an existing UCFB side, `porter.native_dependencies.order_skeleton_dependencies` moves only forward-referenced banks and preserves every resource payload and duplicate. `audit_skeleton_dependencies(rows, require_local=[...])` verifies ordering and required local banks. References supplied by other previously loaded sides are reported separately as external, not assumed missing. Recreate the unit after loading the repaired side; restart the game for a clean comparison.

The standalone CLI can audit a packed side with `--audit-level SIDE.lvl`; use repeated `--require-bank NAME` arguments for custom banks that must be inside that file. The exporter remains resource-only and cannot guarantee that an external integrator loads its bundle before the unit.

## Withdrawn 2.3.0 exports

The reported deformation was traced to the external side packer identifying SKEL resources by their shared first bone name instead of their owning asset. Version 2.2.4 corrected that identity and added a final-bundle pairing audit. Version 2.3.1 introduces a separately checked static ground-offset hierarchy and no longer emits ODF root-scale properties. Reconvert with the current toolkit, integrate the matching model and skeleton banks together before the unit classes, remove the old scale overrides, and audit the final merged side. Restart the game to clear cached resources. The new path has packed-data and offline stock-pose checks; these do not substitute for runtime playtesting.

## Deformed characters and missing weapon hardpoints after merging a side

Audit the final .lvl, not just the separate compiled model files. SKEL INFO starts with the owning asset name. SKEL NAME contains bone names and commonly starts with DummyRoot across many different assets. Using NAME as the identity overwrites unrelated skeletons with the last replacement, while checks of the separate compiled files still pass.

Use porter.native_resources.resource_identity for keyed replacement and audit_model_skeleton_pairs on the decoded final bundle. --audit-level includes this check. It rejects duplicate skeleton identities and missing model/skeleton pairs. A preservation comparison using the same incorrect key cannot establish that unaffected assets survived.
