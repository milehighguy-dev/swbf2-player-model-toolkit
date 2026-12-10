# Proportions, feet and weapon attachments

The converter retains source segment lengths. It articulates limbs into a common rest orientation without forcing them to stock human lengths. Skeleton-only banks retain BF2's required roots, effectors and attachment hierarchy. Their motion remains the stock infantry motion.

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
