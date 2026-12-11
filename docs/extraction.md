# Extraction tools

Open **Extraction tools…** on the app's main screen for these GitHub links and source preparation notes. The tools are external; this converter does not install or run them.

| Game | Project | Purpose |
| --- | --- | --- |
| Galaxy of Heroes | [AssetStudioMod](https://github.com/aelurum/AssetStudioMod) | Export the character Animator or scene hierarchy from Unity bundles to FBX, with its skeleton and textures. Use binary FBX and export scale 1. Raw GOH bundles are not yet direct converter inputs. |
| GOH, advanced preparation | [UnityPy](https://github.com/K0lb3/UnityPy) | Inspect Unity assets and extract textures/material metadata. This was used in our preparation scripts; it is a Python library, not the FBX exporter. It is not required to run the standalone converter. |
| KOTOR I/II | [Holocron Toolset / PyKotor](https://github.com/OpenKotOR/PyKotor) | Browse the game installation and extract the binary MDL, its matching MDX and referenced textures. Some appearances supply a diffuse texture externally through appearance.2da. Preserve TPC/TXI material data when available. |
| Bounty Hunter, related tools | [SWBH Art Tools](https://github.com/milehighguy-dev/swbh-art-tools) | Blender import/export tools and format documentation. This is not a disc extractor. The standalone converter accepts an already extracted humanoid BIN and textures without requiring this plugin. |

**Jedi Academy needs no external extraction tool:** select the downloaded ZIP/PK3 or an unpacked folder directly. Keep its models/, shaders/ and scripts/ hierarchy. The converter uses file references and an available JKA installation to resolve standard dependencies.

The converter does not open Bounty Hunter disc images or raw GOH bundles. The links above explain preparation tools without implying that those extraction steps have been integrated.
