# Material conversion

The standalone reader converts supported source effects into ordinary **BF2 2005 PC** MSH materials. It uses no Blender runtime or plugins. Material conversion is shared across GOH, JKA, SWBH and KOTOR and does not select rules by character name.

## What is converted

| Source effect | BF2 output |
| --- | --- |
| Diffuse and constant colour | Diffuse TGA; source constant colour is baked into its RGB |
| Cutout, blended or additive transparency | Corresponding BF2 flags; opacity retained in diffuse alpha |
| Two-sided or unlit surfaces | Corresponding material flags when identified in source metadata |
| Specular / gloss / reflection mask | BF2 specular flag and colour; gloss in diffuse alpha, or normal-map alpha when available |
| Environment reflection | Envmapped material, TX3D cubemap, generated `-cubemap` texture options |
| RGB tangent normal map | TX1D with normal-mapped material and `-format bump_alpha`; existing normals are not treated as height |
| Explicit Unity AG / DXT5nm normal | Decoded into normalized RGB normals before export |
| Height / bump map | Finite-difference tangent normal map, using source bump scale when available |
| Emission / glow mask | Additional skinned, additive, unlit glow pass; keeps diffuse lighting, opacity and gloss separate |

The material writer retains render type, flags, data bytes, specular colour/power and TX0D–TX3D, including empty intermediate slots. The native compiler translates the authoring render types into engine shader flags; `native_material_validation.json` checks those final flags and texture dependencies. Normal-mapped CPU/GPU vertex layouts are validated as well.

BF2 uses a fixed specular exponent of 32 in the inspected PC runtime, regardless of the authoring exponent. Its glow flag requires the game's glow/postprocessing settings to show bloom. An additive emission pass remains luminous without bloom. HDR emission is clamped to the native texture range and reported. An emission pass adds draw calls and triangles without changing the original base geometry or skin weights.

## Source metadata

**GOH:** Keep `materials.json` (Unity saved properties), `asset_inventory.json` (texture IDs/names), `material_profiles.json` and the extracted textures together. Original Unity metadata takes precedence over generic FBX material defaults. Recognized standard properties include `_MainTex`, `_BumpMap`, `_ParallaxMap`, `_Cube`, `_SpecGlossMap`, `_MetallicGlossMap`, `_EmissionMap`, `_Color`, `_SpecColor` and `_EmissionColor`. The explicitly identified `_BLUECHANNEL_EMISSIVE` mask is translated using `_Mask` and `_IllumAmt`. Available ordinary FBX material/texture connections are used when Unity metadata is absent.

Existing material profiles may explicitly supply `normalMap`, `heightMap`, `environmentMap`, `specularMap`, `emissionMap`, `normalEncoding` (`rgb`, `unity_ag` or `dxt5nm`), `normalFlipY`, `environmentLayout`, `alphaMode`, `specularChannel` or `emissionChannel`. These describe source encoding, not per-character rig rules. Unity MatCap/rim shaders, custom tint masks, and animated/custom effects are reported as unsupported rather than guessed. Metallic/smoothness can only be approximated by BF2 specular/gloss.

**JKA:** Keep the extracted `shaders/` or `scripts/` `.shader` files with the original `models/` tree. The parser recognizes stage images, `alphaFunc`, ordinary blend modes, culling, `tcGen environment`, `alphaGen lightingSpecular`, additive emission stages and glow. Shader names and image paths may differ. Animated textures, UV deformation and arbitrary multi-pass shader programs are reported as approximations. A missing diffuse image is a conversion error; missing optional maps are reported.

A base stage using `blendFunc GL_ONE GL_ZERO` remains opaque. For a separate `alphaGen lightingSpecular` stage, the stage image's RGB luminance supplies the BF2 gloss mask. The light-generated alpha is not read from the diffuse image or the mask image's stored alpha. Coloured highlight maps become scalar gloss, and BF2's fixed highlight response remains an approximation of Raven's multi-pass lighting.

**SWBH:** The BIN material-handler ID is authoritative. Adjacent `materials/*.mat` supplies environment references when required; it does not override a conflicting compiled handler. Supported handlers include opaque lit, sphere reflection (2/3), additive unlit (6), alpha transparency (8/9) and cutout (10/11). Type 3's inverse-alpha reflection mask is converted. A companion `<diffuse-stem>normalmap.dds` is recognized. Undecoded glow masks and vertex-colour lighting modulation are reported.

**KOTOR I/II:** Embedded TPC TXI and adjacent `.txi` metadata identify `envmaptexture`, `bumpyshinytexture`, `bumpmaptexture`, bump strength and additive blending. Extract referenced maps such as `CM_BareMetal` too. Diffuse alpha on reflective materials is converted to inverse-alpha reflection strength, not transparency. MDL constant diffuse colour, object alpha and self-illumination controllers are retained. Different material settings on meshes sharing one bitmap remain separate. TPC cubemaps decode all six faces and mip chains; they are not accepted as character diffuse textures.

## Environment layouts and limits

BF2 cubemaps use the SDK's 4×3 horizontal cross (`+Y` above `-X,+Z,+X,-Z`, with `-Y` below). Six-face TPC or vertical strip inputs use Direct3D face order `+X,-X,+Y,-Y,+Z,-Z`. Supported DDS cubemaps include DXT1/3/5 and ordinary RGB(A). Sphere maps from JKA/SWBH are resampled into a cubemap, which approximates their original view-dependent projection. Explicit latitude/longitude maps can also be resampled. Unknown layouts are reported and omitted.

Bounty Hunter sphere maps use the traced negative UV-V convention converted to positive image-row Y, matching the earlier game-tested conversion. They export 256-pixel cubemap faces with bilinear sampling. The image-row convention is source metadata, independent of character identity; it does not flip the diffuse texture or change JKA's projection convention.

No arbitrary Unity, Raven or proprietary shader program can be reproduced exactly with BF2's fixed material combinations. In particular, opacity and gloss compete for diffuse alpha when no normal map is available; the converter preserves transparency and reports the uniform-specular fallback. Optional maps that were not extracted cannot be recovered from a diffuse texture. Reports distinguish supported translations from approximations and missing data.

## References and checks

The mappings follow the installed BF2 Mod Tools and SWBF-msh-Blender-IO's material enums/writer, SWBH Art Tools' traced material handlers, KotorBlender's MDL/TPC/TXI layouts, Raven shader stages and Unity saved material properties. See [third-party notices](../THIRD_PARTY_NOTICES.md). Native skinned material probes cover diffuse, cutout, specular, reflection, normal, normal+gloss, normal+reflection and additive glow. Compilation and MSH3JS previews are separate from runtime playtesting.
