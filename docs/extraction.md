# Extraction tools

Open **Extraction tools…** on the app's main screen for these project/download links and source preparation notes. The tools are external; this converter does not install or run them.

| Game | Project | Purpose |
| --- | --- | --- |
| Galaxy of Heroes | [AssetStudioMod](https://github.com/aelurum/AssetStudioMod) | Export the character Animator or scene hierarchy from Unity bundles to FBX, with its skeleton and textures. Use binary FBX and export scale 1. Raw GOH bundles are not yet direct converter inputs. |
| GOH, advanced preparation | [UnityPy](https://github.com/K0lb3/UnityPy) | Inspect Unity assets and extract textures/material metadata. This was used in our preparation scripts; it is a Python library, not the FBX exporter. It is not required to run the standalone converter. |
| KOTOR I/II | [Holocron Toolset / PyKotor](https://github.com/OpenKotOR/PyKotor) | Browse the game installation and extract the binary MDL, its matching MDX and referenced textures. Some appearances supply a diffuse texture externally through appearance.2da. Preserve TPC/TXI material data when available. |
| Bounty Hunter PC, extraction | [BunyUtil / Bounty Hunter Mod Loader](https://www.nexusmods.com/starwarsbountyhunter/mods/4) | Extract data.buny and data_1.buny into a separate folder, including decompression of packed resources. BunyUtil is supplied with the Mod Loader. Preserve the extracted hierarchy, then select a humanoid BIN in this converter. |
| Bounty Hunter, optional related tools | [SWBH Art Tools](https://github.com/milehighguy-dev/swbh-art-tools) | Blender import/export tools and format documentation. This does not unpack BUNY archives. After extraction, the standalone converter accepts a humanoid BIN and textures without requiring this plugin. |

**Jedi Academy needs no external extraction tool:** select the downloaded ZIP/PK3 or an unpacked folder directly. Keep its models/, shaders/ and scripts/ hierarchy. The converter uses file references and an available JKA installation to resolve standard dependencies.

The converter does not open Bounty Hunter disc images or raw GOH bundles. The links above explain preparation tools without implying that those extraction steps have been integrated.

## Bounty Hunter PC archive step

The full workflow is **BUNY archive → BunyUtil extraction → BIN + textures → this converter**. BUNY is an archive containing the files; unpacking it does not convert each file into BIN.

Follow the author's [extraction instructions](https://www.nexusmods.com/starwarsbountyhunter/mods/4?tab=description). For each archive, run:

```text
BunyUtil.exe -e "path/to/data.buny" "path/to/extracted"
BunyUtil.exe -e "path/to/data_1.buny" "path/to/extracted"
```

Choose a separate extraction destination and retain relative paths. The converter reads the extracted model, textures and nearby material references. Raw .buny is not a converter input. The verified BunyUtil download is on Nexus Mods; no GitHub repository is claimed here.
