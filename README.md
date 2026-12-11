# SWBF2 Player Model Toolkit

Convert humanoid characters from **Galaxy of Heroes, Jedi Academy, Bounty Hunter, and KOTOR I/II** into **Star Wars Battlefront II (2005), PC** player models.

The portable Windows app includes its runtime, BF2 skeletons, and build tools. **No Blender, plugins, Python, or Mod Tools installation is needed.** Source-game character assets are not included.

## Get started

1. Open the latest successful [Windows build](https://github.com/milehighguy-dev/swbf2-player-model-toolkit/actions/workflows/windows.yml) and download its **SWBF2PlayerToolkit-Windows-x64** artifact. GitHub requires sign-in to download artifacts.
2. Extract the portable ZIP and run **SWBF2PlayerToolkit.exe**.
3. Choose **Input** and **Output**, then click **Convert character**. Leave **Base name** empty for automatic naming.

Input can be an extracted **FBX, GLM, BIN, or MDL**, a source folder, or a JKA **ZIP/PK3**. Keep textures and related files together; the app finds dependencies where possible and asks when it needs help. For files still packed in a game archive, see [extraction tools](docs/extraction.md).

## What it produces

Full and low-detail BF2 models, converted textures/materials, and a custom skeleton using stock animations. Characters default to stock BF2 height; source LODs are used when available. First-person arms are supported for compatible inputs.

Exports contain editable assets, compiled resources in `munged/`, skeleton sources in `skeleton_source/`, and one `conversion.log`. The app does not install into your game.

## More help

- [User guide: inputs, settings, output, and limitations](docs/usage.md)
- [Command line and development](docs/development.md)
- [Troubleshooting](docs/troubleshooting.md)

GPL-3.0-or-later. See [LICENSE](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md). Game content retains its original ownership.
