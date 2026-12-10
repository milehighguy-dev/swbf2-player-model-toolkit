# Bone-driven GOH conversion

Automatic conversion is selected by source format, never by a character or file name. Every GOH humanoid uses the same semantic bone map, signed wrist-axis conventions, socket transport and sole measurement. Output skeletons preserve relative source limb proportions and inherit stock BF2 motion.

## Height policy

Stock height is the default for every source format. Joint names alone do not guarantee the same anatomical pivot across games or GOH rig families. The converter therefore checks the source body and SDK stormtrooper in the same standing rifle idle. The height landmark is the 90th percentile of head surface area above the weighted foot sole, using triangles whose vertices are at least half head-weighted. The triangle-area height distribution is integrated directly, so vertex density does not bias the measurement. Thin antennas and isolated tips do not set the height the way a maximum vertex did. Heads with unusually large appendages can still require an authored choice; Original source height remains available.

Apply one uniform factor to source vertices and joint/socket translations, then rebuild both skeleton detail levels. This preserves proportions, topology, UVs, normals and weights. Wrist poses and weapon attachments are recalculated from the scaled source. The report records the original/reference/final body landmarks, factor and residual. This matches comparable body size, rather than claiming every species has an identical skull shape or joint layout.

Ground contact is baked into `hp_ground_parent`, one static native parent above the animated root. Its base translation cancels the measured sole offset at default root scale 1; the animation root keeps BF2's original translation tracks. Both model inverse binds and the custom skeleton contain the same parent, with the original bone bind worlds retained. High and low detail receive independent baked contact offsets. The helper has no custom motion clip and remains within the native 32-joint animation budget. The preview sampler implements the same parent hierarchy.

Generated ODF properties omit `SkeletonRootScale`, `SkeletonRootScaleLowRes` and `GeometryScale`. Remove old scale overrides when replacing an earlier export, or the baked contact would be adjusted a second time. Original source height disables size normalization but still bakes foot contact. `groundContact` in the report records native scale 1, baked offsets and contact residuals.

## Source hierarchy and bind poses

FBX Model-to-Model connections define transform parents. Bone-to-Deformer connections define skin references and cannot replace those parents. The reader collects all cluster `TransformLink` matrices before evaluating descendants, so an unweighted weapon socket inherits the correct bind wrist instead of an exported animation pose. Repeated bind matrices must agree. Duplicate object names are kept distinct internally; the most complete humanoid `Scaler` branch supplies the mapped bone names. Secondary rigs, such as a pet, do not overwrite the actor.

The reader supports the FBX local rotation/pivot stack and the six Euler rotation orders. Source FBX exports are expected to have baked, ordinary TRS inheritance, as AssetStudio exports do. FBX animation curves, constraints and arbitrary nonuniform scale-inheritance modes are not imported.

## Hands and weapon sockets

The shared GOH convention maps the right wrist axes directly and turns the left wrist axes 180 degrees about local Y to match BF2's sided hand convention. This is a format-level axis mapping, not an actor calibration. Wrist positions, source skin weights and hand shape are preserved; weights are only mapped and quantized to BF2's three-influence budget.

For each side, let `F` be the anatomical limb-fit transform, `S` the source socket bind transform, and `C` the shared sided-axis mapping. The target contact frame is `F @ S @ C`. The native SDK stormtrooper hand supplies one shared contact-to-`hp_weapons` convention. The attachment is:

```text
target_hp = fitted_source_socket @ sided_axes @ native_contact_to_hp
```

The SDK contact is measured in stock hand-local space. No source palm centroid is estimated and no weapon mesh is used to fit a character. A missing socket or an invalid wrist-to-socket chain stops conversion instead of selecting a guessed actor offset. Both source and resulting relative matrices are recorded in `conversion_report.json`.

GOH weapon-prefab child offsets (including a `gun_JNT`) are weapon-specific. They are not copied into the character attachment. Weapon geometry beneath a socket, or geometry weighted entirely to socket descendants, is excluded from the character. A ported weapon still needs its own correctly authored BF2 grip origin.

BF2 uses absolute animated `hp_weapons` tracks. A static `hp_grip_parent` factors the custom bind delta around the inherited stock track; it is native skeleton data, not a runtime function or custom motion clip. The preview pose sampler uses the same factoring.

## Authored wrist roll

A prefab can contain a posed wrist whose axial twist differs from its skin bind. The FBX reader retains that local pose separately from the authoritative bind matrices. Automatic conversion decomposes the wrist rotation into swing and twist about the forearm axis, converts the sided joint convention, and compares a held firearm socket's posed grip against the stock rifle grip reference. A nonzero authored twist that differs by more than five degrees is transported into the hand inverse bind. Unposed wrists, support hands and held props retain the shared convention. Firearm references use GOH prefab role prefixes (`pst_`, `rfl_`, `gat_`) or its `gun_JNT`, rather than actor names.

The hand and attachment binds are adjusted together so their relative matrix stays identical. This changes the hand surface's roll under inherited animation while preserving the weapon's animated matrix. Source vertices, normals and weights are unchanged. The audit report records both rolls, the measured difference and any applied correction; it contains no actor-specific angle table.

## Feet and low detail

Boot geometry determines where an ankle's sole actually lies. Automatic conversion measures the dominant downward-facing support faces, corrects the ankle/toe inverse binds, and verifies the resulting support tilt in the stock idle. This is deterministic geometric measurement, not a saved per-character angle. Ground contact is baked separately for full and low detail at native root scale 1. The low skeleton has no ankle/hand tracks, so its collapsed limbs retain the full-detail neutral contact through compensated geometry.

## First-person arms

Automatic GOH arms use source anatomical sides, whole-arm extraction, shared stock-compatible wrist frames and bone-length scaling. There is no character filename lookup, wrist cut, or actor-specific wrist-volume modification in this path. Explicit historical presets remain available to reproduce older output.

## Validation limits

Tests cover independent FBX hierarchy/bind/socket fixtures, connection-order invariance, secondary rigs, weapon exclusion and socket translation/rotation transport. Native compilation separately checks exported geometry, UVs, normals, bind matrices and CPU/GPU weights. These checks establish data consistency; runtime animation and weapon grip still require playtesting.

## Archived explicit calibrations

The following describes the earlier authoring workflow. These presets are compatibility options, not automatic GOH behavior.

## Profile identity

Use separate `skeleton_profile` and `skeleton_bank` values for different proportions, even when they come from the same game. A shared profile is accepted only when every fitted bind matrix agrees within tolerance. A bank name must be a short lowercase alphanumeric identifier and cannot identify two profiles.

## Feet

`porter/foot_support_profiles.json` records measured full sole support normals. These include pitch and roll; a side-view correction alone missed a significant JKA foot roll during development. `porter/foot_bind.py` corrects the inverse bind around the ankle and toe without rotating the high-detail boot geometry or changing a stock animation.

Presets came from specific humanoid families. For a new family, inspect both feet in a stock standing idle, determine the actual support plane rather than a toe bevel, and add a named profile with left/right `support.normal` values. Normals use the local review axes: forward, up and lateral. Give the model that name as its `calibration_profile`. Grip offsets for the same calibration name can be added separately in `grip_bind.py`.

After conversion, `measure_ground.py` samples five stock idle frames for each detail level. It derives independent `SkeletonRootScale` and `SkeletonRootScaleLowRes` values from the neutral idle support sole. Inspect the other frames in `ground_contact_calibration.json`; terrain, unusual boots and nonstandard proportions still need runtime review.

The native `humanlz` skeleton has no ankle tracks. The low-detail exporter compensates its calf-bound boots against the full-detail idle pose. It preserves low-detail topology, UVs and source high-detail geometry.

## Hands and weapons

`porter/grip_bind.py` records hand-local offsets applied to the skeleton's `hp_weapons` attachment. The actual weapon's `hp_active` must also be authored around its grip. Its `hp_fire` controls the muzzle and cannot repair a grip offset. Offsets are starting values for measured source families; there is no universal correction for every hand or weapon.

Stock infantry animation applies absolute translation tracks to `hp_weapons`; a changed bind translation alone is overwritten. `weapon_attachment_parent.py` factors the custom bind delta into `hp_grip_parent`, retaining the stock local attachment frame beneath it. This adds one static attachment node to each skeleton bank; deforming bone count and custom motion clip count do not increase. The preview sampler uses the same absolute root/weapon translation rule, rather than adding an incorrect bind delta.

`wrist_bind.py` handles the calibrated `goh_large` and `goh_klatooinian` families. It measures the source wrist seam from the hand/forearm weight boundary, corrects the hand inverse-bind basis, and cleans blended palm weights while retaining the short wrist transition. Source hand vertex positions are not sculpted. The low-skeleton hand-to-forearm compensation is applied to both source LODs and generated lowrez geometry. These presets are anatomical calibration data, not universal GOH defaults.

## LOD and shadows

Small head, eye, face and tooth surfaces are retained. Other non-GOH surfaces receive a conservative decimation pass; monolithic GOH surfaces remain intact to avoid destroying facial details. This automated output is a starting LOD and may require asset-specific optimisation.

Skinned convex shadow hulls are generated per dominant bone. Recalculating outside is limited to these closed hulls, not source character surfaces. Check silhouette quality in motion and at the low-detail transition.
