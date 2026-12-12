# Command line and development

[Quick start](../README.md) · [User guide](usage.md)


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


For detailed checks, see [validation](validation.md). For archived Blender authoring, see the [legacy workflow](legacy-blender.md).

## Publishing a Windows release

Set `standalone.__version__` to the release version, commit the changes, then push a matching `vMAJOR.MINOR.PATCH` tag. The Windows workflow checks that the tag matches the app version, runs the tests, audits the source, builds and checks the executable, and packages the ZIP. After those steps succeed, a separate job verifies the ZIP/checksum and attaches both files to a GitHub Release. Public release downloads do not require a GitHub sign-in.

Pushes to `main` and manual workflow runs still produce Actions artifacts without publishing a release. Re-running a successful tag build refreshes that release's ZIP and checksum.

## Maintaining the skeleton library

`resources/rig_families/` holds skeleton-only family descriptors, full/low `basepose.msh` sources, precompiled ZAF banks, notices and a hash manifest. The Windows executable embeds the same files. End users need no source game or Mod Tools installation to reuse them once their character input has been extracted.

To refresh/add families, run `python tools/update_rig_families.py YOUR_LOCAL_CONFIG.json` on Windows. The local JSON list supplies a generic `name`, source `game`, `source` model path and optional conversion `options`. Use the same calibration/height settings as normal conversion. The maintainer tool converts privately with family reuse disabled, copies only skeleton data and banks into the library, and writes the manifest. Do not commit the local config, source models, textures, or temporary converted characters. Review matching and fallback behavior on different characters, native movement and attachment checks, and MSH3JS previews before publishing.
