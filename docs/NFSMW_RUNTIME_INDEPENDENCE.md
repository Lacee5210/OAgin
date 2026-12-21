# NFSMW PC — önálló, játékadat-alapú ARM64 futtatási architektúra

Állapot: részleges megvalósítás a PR #41 fejlesztői ágán; natív fordítás és eszközteszt még nincs (2026-12-20)

## Követelmény

A végleges OAgin NFSMW PC Core telepítés után kizárólag a játék saját adatkönyvtárát igényelheti. Nem követelheti meg, és nem nyithatja meg futás közben az alábbi PC binárisokat:

- `Speed.exe`
- `d3dx9_26.dll`
- `server.dll`

Ezek a fájlok a fejlesztési/build folyamatban felhasználhatók a visszafejtéshez, Ghidra-elemzéshez és statikus újrafordításhoz, de a végfelhasználó játékadat-mappájából hiányozhatnak. A cél nem egy Windows-emulátor és nem egy PE loader, amely a PC-s exe-t futtatja: az x86 függvények ARM64 natív kóddá fordulnak, a játékhoz szükséges adat- és erőforrás-képek pedig a Core részei lesznek.


## Jelenlegi fejlesztési ág állapota

A PR #41 branch-ben két új eszköz készült:

- scripts/embed_nfsmw_pc_images.py: a pontosan azonosított Speed.exe és a D3DX DLL PE32 image-et zlibbel tömöríti, majd generált C++ bájttömbökként teszi a privát natív library buildbe.
- scripts/prepare_nfsmw_self_contained_runtime.py: a rögzített upstream Android-forrást úgy módosítja, hogy a játék PE-image a natív library beágyazott tömbjéből jöjjön, a D3DX module loader is beágyazott tömböt használjon, a boot worker pedig a game-root könyvtárat kapja. A CMake a szervermodul nélkül is konfigurálható, és a LAN-hostolás letiltott.

Fontos kompromisszum: az első generátor jelenleg a teljes eredeti PE fájl bájtjait tömöríti be a natív librarybe, tehát a régi PE .text bájtjai is a tömörített belső image-ben vannak. Ezeket a lifted ARM64 függvények futtatására nem használjuk, de még nem bizonyított, hogy a .text teljesen elhagyható a memory image-ből; lehetnek a kódszekcióban elhelyezett jump-table vagy konstans adatok. Ez a megoldás a külső EXE/DLL fájl futásidejű megnyitását célozza megszüntetni, nem clean-room újraírás, és nem azonos a teljesen önálló, eredeti PE-adatot sem tartalmazó Quake-szerű forrásmotorral.

A forrás patcherhez, PE-generátorhoz és ZIP-visszaállítóhoz regressziós tesztek kerültek a repositoryba. A tényleges pinned upstream patch lefuttatása, a build és a fizikai eszközös teszt még hátravan. A kész állapot csak azután állítható, ha a játék a telefonon úgy indul és jut el gameplay-ig, hogy a három külső fájl fizikailag hiányzik a játékadat-mappából.

## Amit a jelenlegi upstream ténylegesen csinál

A vizsgált upstream rögzített forrásrevízió:

- `codepdbh/nfsmwpc-recompiled`: `df00a1abce60b791db8209984b44007905cd6d2a`
- `nfsu2-recompiled`: `71d6c7f8ce08b7797ad09ab1071a3b6073756bc6`
- `pcrecomp` alap: `35548b8d0fd8aa853da67edcf7cd6134f6b9cdc7`
- `dxvk-native`: `c8dc91fabd00cac11d697ccf07426e798393cd40`

A rögzített upstream Android runtime-ban (a PR #41 patcher előtti kiinduló forrásában):

1. `game_data.h::checkGameData()` megnyitja a `/storage/emulated/0/nfsmw/speed.exe` fájlt, ellenőrzi az MZ fejlécet és a pontos fájlméretet.
2. `guest_runtime.cpp::loadImage()` futás közben újra megnyitja a `Speed.exe` fájlt, feldolgozza a PE32 fejlécet, szekcióit, importtábláját és erőforrás-könyvtárát, majd a nem natív x86 vendégmemória-képet leképezi. A vendégkódot már az előre generált natív dispatch-tábla futtatja, tehát a PE betöltés elsősorban az adatok, importok és erőforrások miatt maradt meg.
3. `guest_modules.inc::loadGuestModule()` futás közben fájlból tölti be a `d3dx9_26.dll` modult, majd annak PE-szekcióit, relokációit, importjait és exportjait dolgozza fel. Eközben a DLL natívra fordított függvényei már a Core-ban vannak.
4. A server.dll az EA LAN-szerver modulja. A játék nélküle is folytathatja a single-player indítást, de telefonról nem lehet LAN-versenyt hostolni. A PR #41 branch CMake patch-e a generált szervermodult opcionálissá teszi; az első build LAN-hostolás nélkül készül.
5. Az `abk_module.py` a hangbankok x86 rutinjait build közben forráskóddá alakítja. A hangbankok játékadatok maradnak; a generált rutinok a natív Core-ba kerülnek.

Hivatkozott upstream forrásfájlok:

- [game_data.h](https://github.com/codepdbh/nfsmwpc-recompiled/blob/df00a1abce60b791db8209984b44007905cd6d2a/android/app/src/main/cpp/game_data.h)
- [guest_runtime.cpp](https://github.com/codepdbh/nfsmwpc-recompiled/blob/df00a1abce60b791db8209984b44007905cd6d2a/android/app/src/main/cpp/guest_runtime.cpp)
- [guest_modules.inc](https://github.com/codepdbh/nfsmwpc-recompiled/blob/df00a1abce60b791db8209984b44007905cd6d2a/android/app/src/main/cpp/guest_modules.inc)
- [CMakeLists.txt](https://github.com/codepdbh/nfsmwpc-recompiled/blob/df00a1abce60b791db8209984b44007905cd6d2a/android/app/src/main/cpp/CMakeLists.txt)
- [abk_module.py](https://github.com/codepdbh/nfsmwpc-recompiled/blob/df00a1abce60b791db8209984b44007905cd6d2a/scripts/abk_module.py)

## Célarchitektúra

### 1. Fejlesztési bemenetek — csak a fordítógépen

| Fájl | Build-felhasználás | Futáskor kell? |
|---|---|---|
| `Speed.exe` | Ghidra, PE/relokáció/import elemzés, x86→C lifting, build-time PE adatkinyerés | **Nem** |
| `d3dx9_26.dll` | D3DX függvények statikus liftingje és PE-adatkinyerés | **Nem** |
| `server.dll` | Opcionális LAN-host kód statikus liftingje, ha később be akarjuk építeni | **Nem** |
| `SOUND/**/*.abk` | AEMS rutinok felismerése/liftingje; egyben játékadat | Igen, a játék hangadataihoz |
| PC játékadat-könyvtárak | Kódgenerálási bemenet és runtime játékadat | Igen |

A fenti három PE bináris és az elemzési/Ghidra output kizárólag a self-host runner privát cache-ében marad. Nem kerülhet be a Core archívumba vagy a publikus OAgin forrásba.

### 2. Speed.exe adatképe — build-time generálás, runtime beágyazás

A PR #41 fejlesztői ágában már elkészült az első buildeszköz, amely a pontosan azonosított PE32 exe-ből tömörített beágyazott PE-image-et generál. Ez az első lépés a külső fájlmegnyitások megszüntetéséhez; a csak szükséges adatot tartalmazó, .text nélküli image még későbbi feladat. Ennek legalább az alábbi információkat kell megőriznie:

- PE image base, image size, entry point és szekciótérkép;
- import descriptorok, IAT/név- és ordinal táblák;
- a játék által használt .rdata, .data és .rsrc adatok;
- a D3DX effektusokhoz szükséges exe-erőforrások;
- a vendégmemória tartományai és a natív dispatch-címekhez szükséges címkonzisztencia.

A végleges, szigorúbb forrásmotor-változatban a PE .text szekció kódbyte-jait el kell hagyni, de csak a Ghidra által feltárt kódszekcióbeli adat-hivatkozások, jump table-ök és konstansok biztonságos áthelyezése után. A jelenlegi első implementáció még nem hagyja el ezeket a bájtokat; ez külön optimalizálási/ellenőrzési mérföldkő.

A PR #41 első megoldása nfsmw_embedded_images.cpp és egy generált manifest formájában a teljes PE32 fájl bájtjait tömörítve ágyazza a natív könyvtárba.

**Fontos:** a PE .text elhagyása csak akkor fogadható el, ha a teljes játék indulási útvonal, resource lookup, importfeloldás, vendégmemória és minden indirekt kódhivatkozás regressziós tesztje bizonyítja, hogy a runtime nem olvassa a régi x86 kódbyte-okat. Nem szabad egyszerűen nullázni a szekciót ellenőrzés nélkül.

### 3. D3DX — statikus kód és beágyazott moduladat

A `d3dx9_26.dll`-ből generált ARM64 függvénykód már a Core része lehet. A fennmaradó PE moduladatot build közben kell előállítani, majd a Core-ba generálni/beágyazni. A `loadGuestModule("d3dx9_26.dll")` nem nyithat meg külső fájlt; a D3DX modult a natív kódtáblával és a beágyazott PE-adatokkal kell inicializálnia.

A PE import/export/relokációs táblákat meg kell őrizni, mert az upstream runtime ezekkel oldja fel a D3DX függvényeket. A modulbetöltésnek az eredeti fájltól függetlennek kell lennie, és a build-manifestben rögzíteni kell a használt referencia DLL SHA-256 értékét.

### 4. server.dll — LAN nélkül is induljon a játék

A `server.dll` ne legyen kötelező runtime adat. A PR #41 fejlesztői patch-e az első single-player buildben letiltja a LAN-hostolást, eltávolítja a server-kód generálásának kötelező CMake-feltételét, és a `server.dll`-t nem állítja vissza. A játék tényleges single-player folytatását eszközteszttel még igazolni kell.

Ha később szükséges a telefonról indított LAN-hostolás, a szerverfüggvények külön, statikusan fordított modulba kerülhetnek — a végfelhasználónak akkor sem kell külső DLL-t másolnia.

### 5. Játékadat-könyvtár ellenőrzése

A runtime indítási ellenőrzése a játék tényleges adatkönyvtárait vizsgálja, nem az exe-t vagy a fejlesztési DLL-eket. A cél telepítési mappa a jelenlegi upstream elrendezés alapján:

\`\`\`text
nfsmw/
├── CARS/
├── FRONTEND/
├── GLOBAL/
├── LANGUAGES/
├── MOVIES/
├── NIS/
├── SOUND/
└── TRACKS/
\`\`\`

A hiányzó vagy sérült játékadatot a Core konkrét fájl-/mappanévvel jelezze. A fejlesztési PE-kre mutató hamis fájlnevek (pl. C:\nfsmw\speed.exe) csak kompatibilitási API-válaszokban szerepelhetnek; tényleges fájlrendszer-olvasást nem okozhatnak.

### 6. OAgin Core Host API v1 integráció

A külön natív recompilation runtime-nak teljesítenie kell a `core-host-sdk/include/oagin/core_plugin_api_v1.h` szerződést:

- `oagin_core_query_v1` export;
- `create`, `surface_created/changed/destroyed`, `input`, `pause/resume`, `destroy`, `last_error`;
- az OAgin által átadott `ANativeWindow` használata;
- touch, billentyűzet és gamepad események leképezése;
- render/audio/game threadek szabályos leállítása.

Az upstream saját Android `NativeActivity`/launcher rétegét nem szabad változtatás nélkül feltételezni, mert az OAgin Core Host Activity adja a Surface- és lifecycle-szerződést. A host-integráció külön mérföldkő, és nem azonos a natív ARM64 fordítással.

## Kötelező elfogadási tesztek

Egy Core csak akkor tekinthető runtime-függetlennek, ha mindegyik teszt sikerül:

1. A telepített játékadatból a `Speed.exe`, `d3dx9_26.dll` és `server.dll` fizikailag hiányzik; a játék single-player módban elindul a menüig és pályáig.
2. A runtime tesztben minden fájlnyitási útvonal naplózva van; egyik tiltott PE-fájlnévre sincs sikeres vagy sikertelen fájlmegnyitási kísérlet.
3. A D3DX effektusok, modellek, textúrák, audio, menük, mentések és pályabetöltés működnek.
4. A `server.dll` hiányában a LAN-host funkció letiltott, de nem akadályozza a single-player indítást.
5. A natív könyvtárak ARM64 ELF64/AArch64/ET_DYN, zárt függőségi leltárúak és 16 KB PT_LOAD kompatibilisek.
6. Az OAgin Core Host ABI v1 callbackek és a fizikai eszközös lifecycle/input tesztek sikeresek.
7. A Core csomagban nincs eredeti exe/DLL, nincs PE .text dump, és nincs teljes játékarchívum.

## Forrásrekompiláció és jogi/kiadási határ

Ez az út **statikus újrafordítás**: a fejlesztés során az eredeti x86 PE-k elemzésével generált natív forrás készül. A végeredmény futás közben nem igényli ezeket a PE-ket. Ez a runtime-függetlenség nem jelenti automatikusan, hogy a generált C/C++ kód vagy az exe/DLL-ből kinyert erőforrások szabadon terjeszthetők.

A generált recompilation forrás, a PE-adatképek és a kereskedelmi játékfájlok magán build/cache területen maradnak, amíg azok licencelési/terjesztési státusza nincs külön ellenőrizve. A nyilvános Engine Core Release nem kapcsolható be pusztán a sikeres ARM64 fordítás miatt.

Ha a cél az is, hogy **a build folyamata se igényeljen soha PE binárisokat**, az már clean-room motor-újraírás lenne: a grafika, hang, fájlformátumok, fizika, AI, játékmenet, mentés és minden platform API új implementálását igényelné. Ez külön, lényegesen nagyobb projekt, és nem azonos a build-time static recompilation megoldással.


## 2026-12-21 — PR regression workflow diagnosis

The repeated PR workflow runs shown in the Actions page were cancelled before Python tests began. The latest run #1166 (job 156391973514) confirms the cause: the workflow cloned the repository's full Git history for about 15 minutes 38 seconds, then began downloading every Git LFS object. It reached the 20-minute job limit during that LFS fetch. The old concurrency setting also used cancel-in-progress, so rapid PR synchronize events could cancel earlier runs.

The regression workflow is now optimized without dropping its source-provenance coverage:
- Git uses a depth-1, blob-filtered checkout of the exact PR merge commit.
- Only third_party/sources/* LFS files are fetched and checked out. These are the large source snapshots used by the source-archive audit; the unrelated Gradle distribution LFS archive is not needed by the Python suite.
- The timeout is 45 minutes and active runs are not cancelled by later pushes.

The test suite still includes the full retained-source archive SHA-256/size audit. The NFSMW ARM64 native build was not started by the cancelled Python-only workflow and has not yet been validated.


## 2026-12-21 — single-player server-source fail-closed hardening

The upstream CMake patch now replaces the server source list with an explicitly empty SERVER_GEN_SOURCES variable after the upstream glob. This means the Core cannot acquire server.dll-derived recompilation C sources from a stale runner cache and cannot set the NFS_SERVER_DLL compile definition. The build script's pre-CMake deletion of the private gen_server directory remains in place. LAN hosting stays disabled for the initial single-player target; it is not merely made optional.


## 2026-12-21 — private input test fixture syntax correction

The first isolated PC workflow after source/LFS hardening (#50766001541) restored the 17 required retained source archives and reached python3 -m compileall. It stopped because a test used an unmatched try block around a TemporaryDirectory fixture. The unnecessary wrapper is removed; TemporaryDirectory itself owns cleanup. No private game data was restored, no Ghidra analysis was run, and no native build started during this failed gate.


## 2026-12-21 — primary chunk manifest compatibility and input availability

The private restore path now reads Reverse_enginering's primary TXT v2 manifest, including Base64 paths, FILE/PART/END_FILE records, and falls back to the legacy JSON v1 manifest only when the text manifest is absent. It keeps strict archive identity, SHA-256, chunk ordering and safe relative-path checks.

The current Reverse_enginering repository still contains only Outlast.zip in its upload manifests. It does not contain the NFSMW Black Edition archive. This is intentionally a fail-closed state: the native builder must not use a different game image or continue with missing Speed.exe, D3DX reference or AEMS sound banks. The owner-supplied NFSMW ZIP must be uploaded and hash-verified before private extraction and Ghidra analysis.
