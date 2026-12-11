"""Verified upstream links and preparation guidance; no installers."""
TOOLS=(
 dict(game='Galaxy of Heroes',name='AssetStudioMod',url='https://github.com/aelurum/AssetStudioMod',description='Export the character Animator or scene hierarchy from its Unity bundles as a binary FBX, with textures. Keep the skeleton and use FBX scale 1. Then choose that FBX as Input.'),
 dict(game='Galaxy of Heroes · advanced',name='UnityPy',url='https://github.com/K0lb3/UnityPy',description='Python library for inspecting Unity bundles and extracting textures and material metadata. Used in our preparation pipeline; it is not the FBX exporter and is not needed to run this converter.'),
 dict(game='KOTOR I / II',name='Holocron Toolset / PyKotor',url='https://github.com/OpenKotOR/PyKotor',description='Browse and extract resources from your KOTOR installation. Export the binary MDL and matching MDX together, plus referenced TPC/TGA textures. Some appearances also need their appearance-table diffuse texture.'),
 dict(game='Bounty Hunter PC · extract first',name='BunyUtil / Bounty Hunter Mod Loader',url='https://www.nexusmods.com/starwarsbountyhunter/mods/4',button='Download page',description='Use BunyUtil, supplied with the Mod Loader, to unpack data.buny and data_1.buny into a separate folder. It handles compressed resources. Keep the extracted folder hierarchy, then choose the character BIN in our converter. Command: BunyUtil.exe -e <archive.buny> <output-folder>'),
 dict(game='Bounty Hunter · optional related tools',name='SWBH Art Tools',url='https://github.com/milehighguy-dev/swbh-art-tools',description='Blender import/export tools and format documentation. This does not unpack BUNY archives. After BunyUtil extraction, our standalone converter reads the BIN and textures directly without requiring this plugin.'),
)
JKA_NOTE='Jedi Academy: no external extraction tool is needed. Choose the downloaded ZIP/PK3 or an unpacked folder directly. Keep models/, shaders/ and scripts/ together; stock dependencies are detected automatically when available.'

def open_tool(url):
 """Open only a listed upstream project in the user's default browser."""
 import webbrowser
 if url not in {tool['url'] for tool in TOOLS}:raise ValueError('Unknown extraction tool link')
 return webbrowser.open(url,new=2)
