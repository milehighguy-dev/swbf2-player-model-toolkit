# Third-party notices

The toolkit is original conversion and validation code extracted from the author's mod pipeline, licensed under GPL-3.0-or-later. Its raw JKA compatibility adaptation operates on the external importer's method and retains the upstream authors' attribution here.

The standalone application uses native binary readers and a direct MSH writer. It does not import or bundle Blender or any of the authoring plugins below. Their format implementations were references for the documented layouts and retain attribution here. The archived version-1 workflow still uses them externally.

| Component | Authors / source | Role |
| --- | --- | --- |
| SWBF-msh-Blender-IO | Will Snyder, PrismaticFlower, Landon Hull / [Calrissian97](https://github.com/Calrissian97/SWBF-msh-Blender-IO) | MSH data structures, Blender geometry gathering, reading and writing |
| Jedi Academy Import/Export Tools | mrwonko, Cagelight and contributors / [repository](https://github.com/mrwonko/Blender-Jedi-Academy-Tools) | GLM/GLA import; GPL-2.0-or-later header in the tested importer |
| SWBH Art Tools | [milehighguy-dev/swbh-art-tools](https://github.com/milehighguy-dev/swbh-art-tools) | Header-driven BIN, source skeleton, materials and animation-reference import |
| KotorBlender | seedhartha and contributors / [repository](https://github.com/seedhartha/kotorblender) | PC MDL/MDX/TPC binary layout reference; source headers GPL-2.0-or-later, project manifest GPL-3.0-or-later. No plugin modules are bundled. |
| Blender | Blender Foundation and contributors | Background authoring runtime and bundled FBX importer |
| Battlefront II PC Mod Tools reference subset | Pandemic / LucasArts | Bundled fixed infantry skeletons/motion references, hand/FPM references and four native PC resource-building utilities; see `resources/bf2/NOTICES.md` and its hash manifest |

The explicitly listed BF2 reference subset is included in the repository and portable executable. Its upstream ownership is separate from the converter licence. No source-game character assets, textures or sound recordings are included. Generated or extracted game content is outside this source-code licence. Obtain any rights or permissions needed for assets you use or redistribute; this repository does not grant them.

## Bundled standalone runtime

Portable Windows builds bundle CPython (Python Software Foundation licence), NumPy and SciPy (BSD licences, plus their included numerical-library notices), Pillow (MIT-CMU/HPND and included notices), Tcl/Tk (Tcl/Tk licences), and the PyInstaller bootloader (GPL with its distribution exception). The portable ZIP includes the corresponding available licence texts under `third_party_licenses/`. These are internal runtime libraries, not user-installed plugins.

The FBX reader is implemented directly with Python's `struct` and `zlib`. No FBX SDK, ufbx package, Blender FBX importer, or other FBX runtime is bundled.
