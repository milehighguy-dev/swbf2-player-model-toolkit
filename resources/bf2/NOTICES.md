# BF2 reference bundle

Source: Star Wars Battlefront II (2005) PC Mod Tools, Pandemic / LucasArts.

This bundle contains the fixed infantry skeleton/motion references, the stormtrooper hand and first-person arm references, and four native PC resource-building utilities used by the converter. They retain their original ownership and notices; the toolkit's GPL licence does not relicense these upstream files.

`manifest.json` records every included binary's size and SHA-256. No source-game character downloads, personal settings, map projects or installed addon files belong in this directory. The native tools use standard Windows system DLLs; unrelated SDK DLLs are not included.

The bundle is checked into the repository and packaged inside the portable app. Normal conversions read it directly and do not locate or require a Mod Tools installation. Updating it is a maintainer operation, not a setup step for users.
