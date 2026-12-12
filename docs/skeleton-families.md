# Reusable skeleton families

Native bank IDs use hyphens because BF2 treats the first underscore as the separator between a skeleton family and its weapon-animation mode. Custom bank names follow the same rule. This keeps names such as `bf2-jka-skeleton_sabre` unambiguous and avoids registering the wrong weapon mode.

The app includes full/low baseposes and precompiled native skeleton banks. Compatible characters copy the same files into their output using the same generic resource names:

| Source rig | Shared bank name |
| --- | --- |
| Standard Jedi Academy humanoid | `bf2-jka-skeleton` |
| Bundled KOTOR humanoid family | `bf2-kotor-skeleton` |
| KOTOR long-neck humanoid family | `bf2-kotor-longneck-skeleton` |
| Bundled Bounty Hunter humanoid family | `bf2-bh-skeleton` |
| Bounty Hunter armored humanoid family | `bf2-bh-armored-skeleton` |
| GOH humanoid families | `bf2-goh-humanoid-skeleton`, `bf2-goh-humanoid2-skeleton`, `bf2-goh-humanoid3-skeleton` |
| GOH large humanoid family | `bf2-goh-large-skeleton` |

Each low-detail bank adds `lz`. For example, compatible Rodian, Weequay, Gran and downloaded JKA models all reference `bf2-jka-skeleton` and `bf2-jka-skeletonlz`. Their model names remain independent. When combining their exports in a side, keep one copy of each shared bank/basepose.

Matching uses the source format/calibration and retargeted anatomical joint positions after the selected skeleton-based height conversion. A common filename, species, game, or bone-name list alone is insufficient. The body-joint tolerance is 0.02 mm. GOH characters with different limb proportions select a different bundled family or use the custom fallback.

Small differences in foot contact or inverse-bind calibration can be transferred to the complete weighted model surface while retaining the bundled bank. The selector checks the neutral surface and representative movement/attachment frames; it rejects a match if the resulting difference exceeds 2 mm or the weapon attachment axes differ. This prevents a generic rig from silently changing a character's proportions or grip. Original vertices, triangles, UVs and weights are not edited in place; the output surface is transported to the selected bind.

If there is no compatible family, the converter generates a model-named custom full/low pair. A new **Skeleton name** override requests a custom pair. Entering an existing shared-family name requests that compatible family; incompatible characters cannot overwrite its reserved resource identity. **Original source height** commonly requires a custom pair when it differs from the bundled stock-height rig.

Shared outputs contain the usual `skeleton_source/<bank>/basepose.msh` files and, when compilation is enabled, the already compiled `<bank>.zafbin` files under `munged/`. Shared skeletons are copied byte-for-byte; ZenAsset/binmunge are skipped for those banks. Meshes and textures still compile normally. The single `conversion.log` states whether a family was reused or a custom skeleton was generated, and records the names to use in the ODF. No setup or additional question is required.

The current library is a starting set of supported families, not a claim that every humanoid in a game has identical anatomy. New families can be added by maintainers without introducing character-name rules. See [development](development.md#maintaining-the-skeleton-library).
