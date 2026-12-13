# OAgin — Windows 11 ARM64 build host (WSL nélkül)

**Cél:** Android `arm64-v8a` natív motorok fordítása Windows 11 x64 alatt, WSL/VM/Linux telepítés nélkül.

A build Windows-folyamatokat használ: Android NDK `windows-x86_64`, Windows SDK Build Tools, Windows JDK, Windows CMake/Ninja. Az OAgin régi Bash buildszkriptjeihez MSYS2 UCRT64 Bash és GNU segédeszközök kellenek. Az MSYS2 nem WSL és nem futtat Linux kernelt; Windows alatt biztosít Bash/Make/Autotools kompatibilitási réteget.

## 1. Forrásfa elhelyezése

A projektet rövid, ASCII karaktereket használó, helyi NTFS útvonalra érdemes kibontani, például:

```text
C:\src\OAgin-0.5.27
```

Ne hálózati meghajtón vagy szinkronizált felhőmappában építs. Az MSYS2 útmutatója a rövid, ASCII útvonalat javasolja a kompatibilitási problémák csökkentéséhez.

## 2. Automatizált környezet-előkészítés

Nyiss PowerShell 5.1 vagy PowerShell 7 terminált a projekt gyökerében:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\windows\Bootstrap-OAginWindowsArm64.ps1
```

A bootstrap:

- telepíti az MSYS2-t a WinGet `MSYS2.MSYS2` csomagazonosítójával, ha még nincs telepítve;
- frissíti az MSYS2 csomagadatbázist és telepíti a Bash, GNU Make, Autotools, Git, Python, CMake és Ninja eszközöket;
- ellenőrzi vagy telepíti a JDK 21-et (Temurin 21);
- letölti a Windows Android command-line tools csomagot, SHA-256 ellenőrzést végez, majd az SDK Managerrel telepíti a platformokat, Build Tools-t és CMake-et;
- a rögzített NDK-verziókhoz a hivatalos Windows ZIP-archívumokat tölti le, majd SHA-1 és `source.properties` revízió-ellenőrzés után telepíti őket;
- interaktívan kéri az Android SDK licencek elfogadását.

Alapértelmezett SDK helye: `%LOCALAPPDATA%\Android\Sdk`. Egyedi célkönyvtár:

```powershell
.\scripts\windows\Bootstrap-OAginWindowsArm64.ps1 -SdkRoot 'D:\Android\Sdk'
```

A telepítéshez internetkapcsolat kell és legalább **10 GB szabad lemezterületet** érdemes biztosítani a három NDK kicsomagolt példányához és az SDK-hoz. A letöltött NDK ZIP-ek a sikeres telepítés után törlődnek, hogy ne foglaljanak további 2,3 GB-ot. Az Android SDK licencfeltételeit a felhasználónak kell elfogadnia. A már telepített MSYS2 vagy Android SDK használatához az útvonal paraméterezhető.

## 3. Környezet-ellenőrzés

```powershell
.\scripts\windows\Invoke-OAginArm64Build.ps1 -PreflightOnly
```

A preflight ellenőrzi a Windows hostot, MSYS2 Bash-t, JDK 21-et, CMake/Ninja/Git/Python eszközöket, Android SDK Platform 35/36-ot, Build Tools 36.0.0-t, valamint az NDK r27c/r28c/r29/r30 pontos revízióját és a Windows host LLVM binárisait.

A három NDK-revízió motoronként van rögzítve. A bootstrap a Windows hosthoz való NDK ZIP-eket használja; nem csomagolja át a korábban feltöltött Linux NDK-kat:

| NDK | Revizió | Felhasználás | Windows ZIP SHA-1 |
|---|---:|---|
| r27c | `27.2.12479018` | FTEQW, Chocolate Doom, GZDoom | `ac5f7762764b1f15341094e148ad4f847d050c38` |
| r28c | `28.2.13676358` | OpenJK, uHexen2, Serious Sam, QuakeSpasm, ioquake3, dhewm3, Yamagi | `086bba43ff2f5eb0e387b15c8278bb4e0d89ba1d` |
| r29 | `29.0.14206865` | Xash3D upstream Android build | `ab3bb30fbb9e6903666d60c55d11e78b04e07472` |
| r30 | `30.0.16248370` | openQ4 / Quake 4 only; separate SDL3/GLES3 engine build | installed by SDK Manager |

A bootstrap Windows host csomagokat telepít. A projektbe korábban feltöltött `commandlinetools-linux`, `platform-tools-latest-linux` és `build-tools_r36_linux` archívumok Linux host binárisokat tartalmaznak, ezért **nem használhatók Windows SDK-ként**. Az Android SDK platformok, Build Tools és CMake telepítése a Windows `sdkmanager.bat` segítségével történik; az NDK ZIP-ek közvetlenül a hivatalos Google repositoryból érkeznek, ellenőrzött SHA-1 összeggel.

**Verziómegjegyzés (2026-12-13):** az openQ4 külön r30 buildet kap. Ez nem változtatja meg az r27c/r28c/r29 verziókra rögzített meglévő motorok eszközláncát; a Quake 4 külön artefaktumként készül.

## 4. Külső, teljes Git-források

Az összes motor buildjéhez egyes külső projektek teljes Git checkoutot és pontos commit rögzítést igényelnek. A ZIP snapshot nem helyettesíti ezeket.

Xash3D FWGS teljes, rekurzív checkout:

```powershell
git clone --recurse-submodules https://github.com/FWGS/xash3d-fwgs.git D:\src\xash3d-fwgs
git -C D:\src\xash3d-fwgs submodule update --init --recursive
```

A GL4ES forrást nem kell külön letölteni. Az automatizmus az OpenJK `native-dependencies.json` függőségzárából olvassa ki a rögzített `v1.1.6` commitot (`c9895df34cd466c23bc60c2bd3db3d87e98fcbe7`), és a build elején letölti/ellenőrzi.

A `GzdoomCommit` teljes, 40 karakteres SHA legyen. Ne branch-nevet vagy rövidített hash-t adj meg: az automatizmus ezt a pontos revíziót tölti le a felülvizsgált Android forkból, és nem követ mozgó `master` ágat.

## 5. Natív ARM64 fordítás

```powershell
.\scripts\windows\Invoke-OAginArm64Build.ps1 `
  -Xash3dSourceDir 'D:\src\xash3d-fwgs' `
  -GzdoomCommit '<40-karakteres-felülvizsgált-GZDoom-commit>' `
  -Jobs 2
```

Az összesített build minden motort sorban újrafordít, beleértve a Quake 4-et is. A meglévő motorok megőrzéséhez és egyetlen motor frissítéséhez ne ezt a teljes rebuild útvonalat használd, hanem az izolált `scripts/build_one_android_arm64.sh openq4` parancsot. Alapértelmezés szerint az összes jelenleg integrált natív motor lefordul, a kimenetek a runtime-modulok `src/main/jniLibs/arm64-v8a` könyvtáraiba kerülnek, majd az ARM64/ELF/16 KB/SONAME/provenance ellenőrzések lefutnak. A végső APK-összeállítás alapértelmezésben ki van hagyva; ehhez add hozzá az `-AssembleApk` kapcsolót.

A build új fordítás előtt érvényteleníti az adott runtime korábbi sikerességi állapotát és törli a régi natív outputot. Hibás vagy hiányos fordítás után nem szabad kézzel „sikeresre” állítani a runtime manifestet.

## 6. Motorlefedettség és korlátok

A jelenlegi `EngineRegistry` 14 motort sorol fel, de ez nem 14 kész Android natív runtime. A közös natív fordítási lánc 11 valóban integrált motor buildlépését kezeli:

1. FTEQW
2. UZDoom/GZDoom Android port
3. Xash3D FWGS
4. OpenJK
5. Chocolate Doom (Doom, Heretic, Hexen, Strife front-endek)
6. uHexen2 / Hammer of Thyrion
7. Serious Sam Classic: The Second Encounter
8. QuakeSpasm
9. ioquake3 (Quake III / Team Arena / OpenArena)
10. dhewm3 (DOOM 3 / Resurrection of Evil)
11. Yamagi Quake II

A többi három katalógusbejegyzés jelenleg nem egyenértékű lefordítható runtime-mal:

- **Zandronum:** motor-metaadat van bejegyezve, teljes OAgin Android runtime/buildlépés nincs.
- **DarkPlaces:** katalógusbejegyzés van, önálló Android runtime/buildlépés nincs.
- **id Tech 4 / openQ4:** a feltöltött openQ4 csomag Android-függőségi forrásokat tartalmaz; ez nem teljes, OAginba integrált Quake 4 motorforrás és nem kész natív runtime.

Ezek nem kerülnek hamisan „sikeres” állapotba a 11 motoros build után. A teljes 14/14 lefedettséghez először a hiányzó Android portokat, JNI/SDL rétegeket és runtime-adaptereket kell implementálni.

További előfeltételek:

- Xash3D csak teljes rekurzív Git checkoutból építhető; a feltöltött ZIP snapshot Git metaadatot és submodule tartalmat nem őriz.
- GZDoom forrását a megadott, teljes SHA alapján tölti le; GL4ES-t az OpenJK projektben zárolt, változatlan SHA alapján készíti elő.
- A motorok fordítása nem állítja, hogy minden játékadat, mod, multiplayer, grafikai útvonal vagy fizikai eszközön futás kész. A futtathatóság külön Android-eszköz tesztet igényel.

## 7. Kézi motor- és APK-ellenőrzés

A natív build sikeres végén a `scripts/verify_arm64_runtime_matrix.py --require-all` ellenőrzi az összes 11 runtime manifestet, a natív könyvtárak ARM64 ELF formátumát, a 16 KB load-segment igazítást és a dinamikus függőségeket/SONAME ütközéseket.

APK összeállításnál a build a külön APK-ellenőrző szkripteket is futtatja. Fizikai Android eszközön ezután továbbra is ellenőrizni kell a renderert, hangot, inputot, mentést, pause/resume folyamatot és a játékadatok betöltését.
