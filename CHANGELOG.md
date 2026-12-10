# Changes

## 2.3.0 - 2026-12-10

- Bake ground contact into a static native parent in both model and skeleton detail levels. Generated ODF properties no longer need root-scale or geometry-scale overrides; stock root-motion tracks retain native scale.
- Match comparable body height in a common stock pose using a surface-area head landmark. Joint pivot differences and thin antennas no longer dictate the visible body size.
- Add native MSH field-preserving scale/contact tools, parent-first ordering and envelope-ID remapping for existing ports. Offset-only edits preserve opaque cloth/tentacle payloads.
- Reject malformed compiled skeleton names and test native contact, root-motion preservation, triangle-area measurement and skin-envelope remapping.

## 2.2.2 - 2026-12-10

- Add a packed-side skeleton dependency audit and stable ordering helper. A custom skeleton must load before the unit class that refers to it, or BF2 can retain the stock rig.
- Add `--audit-level` and repeatable `--require-bank` CLI options and document the missing-bank symptom.
- Test forward references, already-valid ordering, externally supplied banks, animation parent suffixes and duplicate payload preservation.

## 2.2.1 - 2026-12-10

- Derive stock-height scale from head and ankle joints in the upright infantry bind instead of mesh extrema. Antennas and headwear no longer shrink the body.
- Report skeletal spans explicitly and test that changing mesh height cannot affect the scale factor.
- Preserve the single uniform scale and Original source height option across supported games.

## 2.2.0 - 2026-12-10

- Match stock stormtrooper standing height by default while uniformly preserving source proportions across geometry, full/low skeletons and attachments.
- Add Stock BF2 height / Original source height in the app and `--height stock|original` on the CLI.
- Record height normalization measurements and validate the final height separately from ground-contact root scaling.

## 2.1.1 - 2026-12-10

- Retain authored prefab wrist poses separately from skin binds and check held-weapon wrist twist against the stock grip reference.
- Transport significant authored grip roll through inverse binds without editing source hand geometry or changing animated weapon attachment matrices.
- Add swing/twist and animated attachment invariance regressions.

## 2.1.0 â€” 2026-12-10

- Fix FBX Model parents being overwritten by skin-cluster connections. Resolve authoritative bind matrices before attachment descendants and preserve duplicate prefab rig names separately.
- Use one automatic GOH bone/socket path across actors: source wrist frames, authored weapon sockets, shared native grip conventions and measured sole support. Remove filename-based calibration selection and source-palm fitting.
- Separate actor skin from attached weapons, mixed gun/body surfaces and secondary pet rigs through hierarchy/weights rather than character exceptions.
- Export automatic GOH complete first-person arms using shared frame conventions and bone-length scaling. Keep old named presets opt-in.
- Add independent graph, bind, socket, Euler-order and weapon-filtering regression fixtures. No game assets are included.

## Earlier work â€” 2026-12-10

- Preserve custom weapon grip offsets under stock `hp_weapons` animation by factoring them into a static attachment parent. Match the engine's absolute root/attachment translation rule in previews.
- Add the reviewed GOH wrist seam, inverse-bind, palm weight and low-detail compensation fixes, plus updated Klatooinian, large-body and Gran calibration data.
- Add optional complete first-person arms with fixed anatomical basis conversion, intact wrist-crossing faces, source-hash checks and separate native FPM levels. Retain the accepted local Quarren/Klatooinian wrist-volume correction.
- Extend native skin/surface/triangle checks to optional FPM exports and add asset-free handedness, reference-configuration and attachment-math checks.
- Keep authored source LOD support and the GOH/JKA/Bounty Hunter input adapters. No game assets, audio, private configurations or generated outputs are included.
