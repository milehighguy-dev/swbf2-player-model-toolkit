"""Verified upstream links and preparation guidance; no installers."""
TOOLS=(
 dict(game='Galaxy of Heroes',name='AssetStudioMod',url='https://github.com/aelurum/AssetStudioMod',description='Export the character Animator or scene hierarchy from its Unity bundles as a binary FBX, with textures. Keep the skeleton and use FBX scale 1. Then choose that FBX as Input.'),
 dict(game='Galaxy of Heroes · advanced',name='UnityPy',url='https://github.com/K0lb3/UnityPy',description='Python library for inspecting Unity bundles and extracting textures and material metadata. Used in our preparation pipeline; it is not the FBX exporter and is not needed to run this converter.'),
 dict(game='KOTOR I / II',name='Holocron Toolset / PyKotor',url='https://github.com/OpenKotOR/PyKotor',description='Browse and extract resources from your KOTOR installation. Export the binary MDL and matching MDX together, plus referenced TPC/TGA textures. Some appearances also need their appearance-table diffuse texture.'),
 dict(game='Bounty Hunter · related tools',name='SWBH Art Tools',url='https://github.com/milehighguy-dev/swbh-art-tools',description='Blender import/export tools and format documentation for Bounty Hunter. This is not a disc extractor. Our standalone converter reads an already extracted BIN with its textures directly; it does not require this plugin.'),
)
JKA_NOTE='Jedi Academy: no external extraction tool is needed. Choose the downloaded ZIP/PK3 or an unpacked folder directly. Keep models/, shaders/ and scripts/ together; stock dependencies are detected automatically when available.'

def open_tool(url):
 """Open only a listed upstream repository in the user's default browser."""
 import webbrowser
 if url not in {tool['url'] for tool in TOOLS}:raise ValueError('Unknown extraction tool link')
 return webbrowser.open(url,new=2)
