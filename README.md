# SWBF2 Player Model Toolkit — standalone

Convert humanoid characters from **Galaxy of Heroes**, **Jedi Academy**, **Bounty Hunter**, and **KOTOR I/II (PC)** into **Battlefront II (2005), PC** player models.

**The Windows app requires no Blender, plugins, Python installation, or package setup.** It reads the original model formats and writes BF2 MSH files directly. Its runtime is bundled in one executable.

## Use the app

Portable ZIPs are available from the artifacts on the latest successful [Windows build](https://github.com/milehighguy-dev/swbf2-player-model-toolkit/actions/workflows/windows.yml).

1. Extract the portable Windows ZIP and open **SWBF2PlayerToolkit.exe**.
2. Choose **Input**: an original **FBX**, **GLM**, **BIN**, or **MDL**, a source folder, or a downloaded JKA **ZIP/PK3**.
3. Choose **Output**, then click **Convert character**.

That is the normal setup. BF2 skeletons, motion/hand references and native build tools are included in the repository and portable app. It detects nearby texture folders, extraction metadata and JKA referenced files automatically. If a download contains several models, it asks which character to use with yes/no questions. If required files are missing, it offers to browse for them. Advanced settings stay collapsed until needed.

**Character height defaults to Stock BF2 height.** The converter compares head-to-ankle joint height against the SDK infantry skeleton to derive one uniform scale, keeping source proportions. Antennas, hats and other mesh extremities do not affect it. Choose **Original source height** under Advanced options to preserve the source size. Both the mesh and custom skeleton are scaled together; native weapon grip offsets are recalculated afterward.

**No ODF scale overrides are needed for new exports.** Ground contact is baked into matching full/low model skeletons and animation banks while preserving stock root motion. When replacing an older conversion, remove its `SkeletonRootScale`, `SkeletonRootScaleLowRes` and `GeometryScale` overrides and use the newly generated model/bank pair together.

**Source materials now pass through a shared BF2 material converter.** It translates supported reflection, specular/gloss, glow/emission, transparency and bump/normal-map effects for all four games. Keep the original shader/TXI/material metadata and referenced textures beside the extracted assets. The single conversion log lists material limitations and missing dependencies. See [material conversion](docs/materials.md) for source requirements and limits.

The app remembers output and source-game folders; no Mod Tools installation is needed. A new or empty output folder is used directly; if it already contains files, the app offers a fresh child folder. It never overwrites an earlier conversion or installs into your game. Native compilation runs by default. Advanced options lets you export editable MSH sources only.

You supply the source model or JKA download. The fixed BF2 reference bundle is checked into `resources/bf2/` and embedded in the executable: full/low infantry skeletons, stock fitting/validation motions, hand/FPM references and four native PC build utilities. Its SHA-256 manifest is checked by packaging/development tests. No external Mod Tools directory, Blender or plugins are required. Source-game character assets are not included.

## JKA downloads: no manual extraction

Pass a downloaded ZIP or PK3 directly to the app or command line. A ZIP containing a PK3 is supported. Both the app and CLI also accept an unpacked PK3 folder; keep its `models/` and `shaders/` tree together. A package or folder with one GLM is selected automatically. The original source and installed game are read-only.

```powershell
SWBF2PlayerToolkit.exe "C:/Downloads/model.zip" "C:/Ports/test"
```

Mods often omit JKA's standard skeleton or stock textures. The toolkit detects a Steam JKA installation, including additional Steam libraries, and extracts the needed stock dependencies automatically into temporary staging. Self-contained packages work without JKA installed. If auto-detection cannot find the game, supply `--jka-game "C:/Games/Jedi Academy"`; missing files produce a specific error. The toolkit does not download the game.

For a package or folder containing multiple models, answer the guided questions or add `--model "models/players/name/model.glm"`. `--skin` selects an appearance that shares a model; several skins do not require several GLMs. Source preparation happens privately; it does not add report files to the export. ZIP/PK3 preparation currently supports JKA. Folders containing FBX/BIN/MDL files also support guided model selection, keeping their original relative layout. Direct GLM input uses the same automatic dependency preparation as a PK3.

## Source files

The app's **Extraction tools…** button opens the relevant project/download pages, grouped by game, with preparation notes. See [extraction tools](docs/extraction.md) for the same links and the distinction between extraction tools and optional import plugins.

| Game | Choose | Also needed |
| --- | --- | --- |
| Galaxy of Heroes | Binary `.fbx` character export | Extracted textures. Adjacent `material_profiles.json`, `materials.json`, `asset_inventory.json` and `textures/` folders are detected when present. |
| Jedi Academy | `model.glm` | Keep the extracted `models/` hierarchy, requested `.gla` skeleton, default `.skin`, and textures together. |
| Bounty Hunter PC | Skinned humanoid `.bin` | First unpack data.buny/data_1.buny with BunyUtil from Bounty Hunter Mod Loader; see [extraction](docs/extraction.md). Keep textures and material references nearby. No Blender plugin is needed. |
| KOTOR I/II PC | Binary humanoid `.mdl` | Matching `.mdx` beside it, plus extracted TPC/TGA/PNG/DDS diffuse textures. Use Diffuse override for an appearance-table texture. |

KOTOR support reads original MDL/MDX skin weights and rigid surfaces directly. TPC decoding is built in, including RGB/RGBA and DXT1/DXT5 textures. Choose **Diffuse override** (or CLI `--diffuse`) when the game supplies a model’s texture through `appearance.2da` instead of storing it in the MDL. This explicit override applies to all visible meshes.

Use a self-contained humanoid/NPC model for a complete character. Separate body/head pairs are not automatically assembled. Console/ASCII MDL, source animations and creature rigs are outside this reader. Source KOTOR models have no authored mesh LOD chain here; the converter reports when it retains full geometry on the low-detail BF2 skeleton.

Select **Texture folder** if textures are stored separately. Automatic GOH conversion uses the source skeleton, bind matrices and authored `Left_wpnJNT` / `Right_wpnJNT` sockets. It does not inspect character filenames or select actor-specific hand, grip or foot corrections. Unusual bone naming requires an explicit bone map. Historical calibrations remain available only when selected explicitly.

## Output

Conversions save only usable assets and **one `conversion.log`**:

```text
longotwoguns.msh
longotwoguns.msh.option
longotwoguns_low1.msh
longotwoguns_low1.msh.option
Hum_Longo_Tie.tga
Hum_Longo_Tie.tga.option
...other source-named textures...
munged/
    longotwoguns.model
    longotwoguns_low1.model
    Hum_Longo_Tie.texture
    longotwoguns_skeleton.zafbin
    longotwoguns_skeletonlz.zafbin
    longotwoguns.lvl
skeleton_source/
    longotwoguns_skeleton/basepose.msh
    longotwoguns_skeletonlz/basepose.msh
conversion.log
```

First-person model sources and their munged level are included when first-person export is enabled for that source. `--sources-only` omits `munged/`.

**Naming:** leave the optional **Base name** empty to infer the model name from the input. Skeletons inherit that model name. Source texture stems and case are retained, changing the extension to `.tga` / `.texture`. Generated emission maps and genuine filename conflicts receive a readable suffix; the log records renames. Compiler `.option` files remain beside the source assets so they can be rebuilt correctly.

Entering a Base name applies it to the model/skeleton and prefixes the original texture names. Advanced options allow separate **Model name**, **Texture prefix** and **Skeleton name** overrides. The CLI equivalents are `--name`, `--model-name`, `--texture-name` and `--skeleton-name`.

The log contains conversion messages, material limitations, any errors/compiler diagnostics and the geometry/skeleton names to use in an ODF. Failed conversions write their error to that same log. JSON reports, request lists, handoff folders and intermediate builds stay in temporary staging and are not exported.

Full and low-detail models preserve authored source LODs when available. When no authored LOD exists, full geometry is retained on the low-detail skeleton and the log states it. Stock-height matching, baked ground contact and supported BF2 material effects are unchanged.

**Normal conversion does not run the development test suite.** It reads the input, converts it and optionally compiles native resources, reporting bad inputs and compiler errors. Deep geometry/weight/material/motion checks remain development operations; `--validate OUTPUT` explicitly runs those checks on a completed export without adding report files. Package integrity checks are available through `--self-test`.

Automatic GOH first-person export transplants complete arms using shared stock hand frames and bone-length scaling, with no character-name lookup or supporting-wrist sculpting. Named first-person presets remain explicit compatibility options. JKA and Bounty Hunter first-person presets must be selected explicitly. See [first-person arms](docs/firstperson.md).

The FBX reader keeps Model parents separate from skin-cluster links, propagates bind transforms to sockets, selects the most complete humanoid rig when a prefab also contains a pet, and excludes attached or separately skinned weapons. Weapon-specific grip origins belong to the weapon conversion, not character skeleton rules. See [bone and socket conversion](docs/calibration.md).

Character-specific kitbashes, cloth/tentacles, weapons, voices and combat animations are separate work. The previous authoring implementation remains archived as `legacy_blender.py`; it is not loaded or bundled by the standalone app. See the [archived workflow](docs/legacy-blender.md) for those tools.

Development checks are separate from runtime playtesting. Check a newly converted character in your test map before distributing it.

## Command line / development

The shortest command is:

```powershell
SWBF2PlayerToolkit.exe "input/model.pk3" "output/my_character"
```

`--input` / `--source` and `--output` are equivalent. The converter always uses its bundled BF2 references and build utilities; saved SDK paths and SDK environment variables are ignored. JKA source dependencies still use model/skin/shader references, nearby game folders, `JKA_GAME`, saved game paths and installed Steam libraries. These belong to the input model, not a BF2 SDK installation.

A terminal session asks `[Y/n]` questions. Missing paths use a file/folder picker in the app or a path prompt in the CLI; yes/no alone cannot supply an unknown file location. `--sources-only` skips native compilation. Explicit overrides remain available.

For scripts and assistants, `--non-interactive` returns exit **2** plus a JSON `needs_input` question on stderr, without starting output when source dependencies are unresolved. Resume the same command with `--answer ID=yes` or `--answer ID=no`; requested file/folder paths use `--answer ID=PATH`. Keep earlier answers when resuming later questions. Exit **3** means the user cancelled; exit **1** means a conversion error. Piped input is noninteractive by default; `--interactive` enables prompts explicitly.

The executable supports the same switches as `toolkit.py`. When working from source, use Python 3.12 and install `requirements.txt`. This is only for developers; users of the portable app do not need Python.

```powershell
python toolkit.py
python toolkit.py --source "C:/Assets/character/model.glm" --output "output/character" --compile
python toolkit.py --source "C:/Assets/character.fbx" --textures "C:/Assets/textures" --output "output/character"
python toolkit.py --source "C:/Assets/character.fbx" --height original --output "output/original_size"
python toolkit.py --source "C:/Assets/n_trandoshan.mdl" --output "output/trandoshan" --compile
python toolkit.py --source "C:/Assets/n_duros.mdl" --diffuse "C:/Assets/n_duros04.tpc" --output "output/duros"
python toolkit.py --validate "output/character"
python toolkit.py --source "C:/Assets/character/model.glm" --first-person rodian --output "output/character" --compile
python -m unittest discover -s tests -v
```

Use `--asset-root`, `--gla` or `--skin` when a JKA extraction uses a different layout. `--profile` selects an existing anatomical calibration. A nonempty output triggers a question offering a new child folder, preserving earlier conversions.

To build the Windows executable:

```powershell
python -m pip install -r requirements.txt
python -m pip install pyinstaller==6.22.3
python tools/build_standalone.py
```

The executable is written to `dist/SWBF2PlayerToolkit.exe`. The build embeds the tracked BF2 reference bundle. It excludes source-game character assets, local configuration, archived authoring tools and external importers. Updating the fixed bundle is a maintainer operation; users never need Mod Tools.

## Licence

GPL-3.0-or-later. See [LICENSE](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md). Extracted game content is not covered by the source-code licence.
