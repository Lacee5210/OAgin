# OAgin 0.5.79

- Add a dedicated Quake Enhanced / KEX rerelease profile for FTEQW.
- Stage the user's original `rerelease/id1/pak0.pak` and the basedir-level `QuakeEX.kpf` without extracting or modifying commercial game data.
- Validate the KPF support archive and keep classic Quake data routing separate.
- Improve FTEQW Android startup diagnostics through Logcat.
- Reuse the previously verified FTEQW ARM64 native build and all other engine artifacts; no native engine rebuild is part of this update.
- Quake Enhanced target-device retest is still required.
