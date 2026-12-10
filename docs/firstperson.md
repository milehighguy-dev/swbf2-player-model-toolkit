# Standalone complete first-person arms

The desktop app now exports complete arms without Blender, plugins or a separate game-data/animation-bank configuration. Under Optional, choose a first-person preset or leave Automatic selected for a GOH humanoid. The source SDK supplies both the stock FPM mesh and rifle-idle reference animation.

CLI example:

```powershell
python toolkit.py --source "C:/Assets/rodian/model.glm" --sdk "C:/BF2_ModTools" --output "output/rodian" --first-person rodian --compile
```

The exporter keeps existing faces across the wrist, retains left/right identity, uses fixed bind-frame rotations, and writes separate `compiled/FPM/` levels. ODF path templates are written under `handoff/`; replace `YOURADDON` with the addon name. Automatic GOH export uses shared stock wrist frames and scales by forearm bone length, without looking up character names or sculpting wrists. Named presets are explicit compatibility options for previously reviewed source bodies. Runtime poses still need checking in a test map.

## Archived version-1 authoring workflow

# Complete first-person arms

This optional exporter starts with the toolkit's reviewed third-person `.msh`, retains complete arm/hand faces, and maps their bind frames onto the stock BF2 first-person rig. Arms retain their own left/right identity. Fixed semantic basis matrices choose orientation; geometry and weapon landmarks do not choose a rotation. Forearm/hand transforms meet at the stock wrist and blend across the existing faces, so extraction does not introduce a cut at the wrist.

Run `convert` first. Set `first_person_profile` on each roster entry you want to export. Included measured presets are `rodian`, `gran`, `weequay`, `nikto`, `hondo`, `quarren` (GOH large-thug body arms), and `klatooinian`. They describe those specific source families; do not select an arbitrary preset for a different model. New families need measured left/right basis and uniform-scale entries in `porter/fpm_anatomical_reference.json`.

Add the following object to your local configuration, using your own resource paths:

```json
{
  "fpm_reference": {
    "game_data": "C:/Games/Star Wars Battlefront II/GameData",
    "animation_zaf": "C:/modding/stock-fpm/humanfp.zafbin",
    "animation_zaa": "C:/modding/stock-fpm/humanfp.zaabin"
  }
}
```

The stock reference mesh is read from your SDK's `assets/sides/all/msh/PC/all_1st_trooper.msh`; native hand geometry is read from your game's `data/_LVL_PC/FPM/all/alltroop.lvl`. The ZAF/ZAA paths identify locally extracted or compiled stock `humanfp` animation resources. They are required only for the optional Quarren/Klatooinian supporting-wrist volume correction. That local correction follows the accepted stock rifle-idle reference and leaves distal fingers, topology, UVs, and skeleton placement unchanged. Other presets preserve their transferred geometry. No stock models or animation banks are distributed with the toolkit.

```powershell
python legacy_blender.py --config local.json firstperson
python legacy_blender.py --config local.json compile
python legacy_blender.py --config local.json validate
```

The exporter writes MSH/options, `firstperson_manifest.json`, and per-character source-vertex mapping reports. It verifies that no new wrist boundary was created, both arms retain their own side's bones, weights and normals are valid, textures resolve, and the third-person source hash is still current. Re-run `firstperson` after changing the third-person mesh. Compile produces one `compiled/FPM/<prefix>_1st_<key>.lvl` per exported character in addition to the ordinary resource bundle.

For an addon with those levels copied into `data/_LVL_PC/FPM`, the unit property has this form (replace both addon and model names):

```text
FirstPerson = "..\..\..\addon\YOURADDON\data\_LVL_PC\FPM\port_1st_rodian;port_1st_rodian"
```

The native stock first-person animations are still provided by the game. The toolkit never installs into the game or changes loadouts. Inspect rifle, pistol, rocket, reload and grenade poses before shipping a new calibration; source validation is separate from in-game appearance.
