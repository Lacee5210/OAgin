# OAgin 0.5.27 — Windows 11 / WSL nélküli ARM64 fordítórendszer ellenőrzése

Dátum: 2026-11-23

## Automatizálás ellenőrzött elemei

- `scripts/windows/Bootstrap-OAginWindowsArm64.ps1`: WinGet/MSYS2 UCRT64, JDK 21, Windows Android command-line tools, SDK Platform 35/36, Build Tools 36.0.0 és SDK CMake 3.22.1 előkészítése.
- A Windows command-line tools ZIP SHA-256 ellenőrzése, majd az `sdkmanager.bat` licence- és csomagkezelése.
- A motoroknak megfelelő Windows NDK r27c/r28c/r29 archívumok letöltése, SHA-1 és `source.properties` verzióellenőrzése.
- `scripts/android_ndk_host.sh`: Linux/macOS/Windows NDK host tag feloldása; a Windows hosthoz `windows-x86_64`, `.exe` és a megfelelő LLVM PATH beállítás.
- `scripts/windows/Invoke-OAginArm64Build.ps1`: Windows preflight, korlátozott párhuzamosítás, 11 natív runtime build elindítása, opcionális APK-összeállítás.
- A Windows build útmutató dokumentálja a teljes és rekurzív Xash3D checkoutot, a GL4ES OpenJK-függőségzárból történő automatikus előkészítését, a GZDoom SHA-pinjét, a natív build és az APK build külön lépéseit.

## Teszteredmények

| Ellenőrzés | Eredmény |
|---|---|
| Pytest összegyűjtés | 164 teszt |
| Projekt pytest | 162 passed, 2 skipped |
| Paraméterezett esetek | 22 subtests passed |
| Bash szintaxis (`scripts/`, `tools/`) | PASS |
| Python bytecode fordíthatóság (`scripts tools tests`) | PASS |
| Szintetikus Windows NDK host | PASS (`windows-x86_64`, `.exe`) |
| Megtartott forrásarchívum SHA-256 audit | 17/17 PASS, 0 issue |
| Natív runtime audit | 1/11 verified (OpenJK) |

A tesztek `python3 -m pytest` paranccsal, három önálló csoportban futottak le (a sima `pytest` parancs ebben a konténerben más `sys.path`-ot állít be):

```bash
python3 -m pytest -q tests/test_android_builder_environment.py tests/test_windows_arm64_build_system.py tests/test_arm64_readiness_audit.py tests/test_arm64_runtime_matrix.py
# 42 passed, 22 subtests passed

python3 -m pytest -q tests/test_openjk_integration.py tests/test_chocolate_doom_integration.py tests/test_fteqw_activity_lifecycle.py tests/test_xash3d_integration.py
# 54 passed, 2 skipped

python3 -m pytest -q tests/test_dhewm3_integration.py tests/test_dhewm3_java_harness.py tests/test_ioquake3_integration.py tests/test_quakespasm_integration.py tests/test_serioussam_integration.py tests/test_serioussam_java_harness.py tests/test_yamagi_integration.py tests/test_yamagi_java_harness.py
# 66 passed
```

A három csoport összesítve 162 sikeres tesztet, 2 kihagyott tesztet és 22 sikeres `unittest.subTest` ellenőrzést tartalmaz. A szintaxisellenőrzés a `scripts/` és `tools/` felső szintű Bash szkriptjeit vizsgálta (`bash -n`), a Python bytecode ellenőrzés a `scripts/`, `tools/` és `tests/` könyvtárakat (`python3 -m compileall -q`). A forrásarchívum-audit a projekt saját manifestje alapján 17/17 ZIP/TAR archívumot ellenőrzött.

## Nem végrehajtható ellenőrzések

- A PowerShell-szkriptek futtatása és PowerShell parserrel történő ellenőrzése nem volt lehetséges, mert ebben a fejlesztői konténerben nincs PowerShell.
- A Windows NDK-k és az Android SDK telepítése, tényleges natív motorfordítás és APK-összeállítás nem történt meg. Nincs Windows host, Windows SDK/NDK és a szükséges internetes eszközkörnyezet.
- Az Android-eszközön történő játékindítás, renderelés, hang, vezérlés és pause/resume tesztelés szintén nem történt meg.

## Fontos lefedettségi korlát

A közös fordítási mátrix 11 jelenleg integrált Android ARM64 motor buildlépést fed le. Az `EngineRegistry` 14 bejegyzése közül Zandronum és DarkPlaces nem rendelkezik OAgin natív Android buildlépéssel; az openQ4 feltöltött csomagja SDL3/OpenAL függőségi forrás, nem teljes Quake 4 motorforrás. Ezeket a rendszer szándékosan nem jelenti sikeres buildnek.

A forrásban jelenleg egy runtime, az OpenJK rendelkezik 9 darab szerkezetileg ellenőrzött ARM64 natív könyvtárral. A többi 10 motor buildjének tényleges eredményét a felhasználó Windows gépén kell létrehozni; az automatizálás és a hostfüggetlen tesztek sikere nem bizonyítja a Windows natív fordítás sikerét.
