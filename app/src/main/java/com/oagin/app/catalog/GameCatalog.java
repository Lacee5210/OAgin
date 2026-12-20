package com.oagin.app.catalog;

import com.oagin.app.storage.StorageRepository;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** Catalog of games/data packs that can be routed to an engine family. */
public final class GameCatalog {
    private static final List<String> DOOM_MODS = Arrays.asList("wad", "pk3", "pk7", "zip", "pkz", "7z", "pak", "grp", "deh", "bex");
    private static final List<String> QUAKE1_MODS = Arrays.asList("pak", "pk3", "cfg", "bsp", "dat");
    private static final List<String> QUAKE2_MODS = Arrays.asList("pak", "pk3", "cfg", "bsp");
    private static final List<String> QUAKE3_MODS = Arrays.asList("pk3", "pkz", "pak", "cfg", "bsp");
    private static final List<String> IDTECH4_MODS = Arrays.asList("pk4", "pk3", "cfg");
    // OpenJK add-on loading stays disabled until the Android fs_game/profile bridge is verified.
    private static final List<String> JEDI_MODS = Collections.emptyList();
    private static final List<String> XASH_MODS = Collections.emptyList();
    private static final List<GameDefinition> BUILTIN_GAMES;
    private static final List<GameDefinition> GAMES = new ArrayList<>();

    static {
        List<GameDefinition> games = new ArrayList<>();
        // Freedoom is deliberately separate: its IWADs must not also be reported as commercial DOOM.
        games.add(game("doom1", "DOOM", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "Original DOOM episode data", arr("doom.wad"), DOOM_MODS));
        games.add(game("doom2", "DOOM II", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "DOOM II data", arr("doom2.wad"), DOOM_MODS));
        games.add(game("freedoom", "Freedoom", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "Freely licensed replacement game data", arr("freedoom1.wad", "freedoom2.wad"), DOOM_MODS));
        games.add(game("finaldoom-tnt", "Final Doom: TNT – Evilution", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "Final Doom TNT IWAD", arr("tnt.wad"), DOOM_MODS));
        games.add(game("finaldoom-plutonia", "Final Doom: The Plutonia Experiment", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "Final Doom Plutonia IWAD", arr("plutonia.wad"), DOOM_MODS));
        games.add(game("heretic", "Heretic", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "Heretic data", arr("heretic.wad"), DOOM_MODS));
        games.add(game("hexen", "Hexen", "Doom / id Tech 1", arr("gzdoom", "zandronum", "chocolate-doom"), "Hexen data", arr("hexen.wad"), DOOM_MODS));
        games.add(game("hexen2", "Hexen II", "Hexen II / Quake family", arr("uhexen2", "fteqw"), "Registered Hexen II data1 package (pak0.pak and pak1.pak)", arr("data1/pak0.pak"), Collections.emptyList()));
        games.add(game("hexen2-portals", "Hexen II: Portal of Praevus", "Hexen II mission pack", "uhexen2", "Portal of Praevus pak3.pak; original Hexen II data1/pak0.pak and pak1.pak are also required", arr("portals/pak3.pak"), Collections.emptyList()));
        games.add(game("half-life", "Half-Life", "GoldSrc", arr("xash3d"), "Original Half-Life valve game directory; original game data is required", arr("valve/pak0.pak"), XASH_MODS));
        games.add(game("half-life-opfor", "Half-Life: Opposing Force", "GoldSrc expansion", arr("xash3d"), "Opposing Force gearbox data; base Half-Life data is also required", arr("gearbox/pak0.pak"), XASH_MODS));
        games.add(game("half-life-blueshift", "Half-Life: Blue Shift", "GoldSrc expansion", arr("xash3d"), "Blue Shift bshift data; base Half-Life data is also required", arr("bshift/pak0.pak"), XASH_MODS));
        games.add(game("serioussam-se2", "Serious Sam Classic: The Second Encounter", "Serious Engine 1", "serioussam", "Complete Second Encounter installation required: all eight GRO packages from the same installation. Runtime readiness is checked against the bundled ARM64 manifest; original game data is not included.", arr("SE1_00.gro"), Collections.emptyList()));
        games.add(game("strife", "Strife", "Doom / id Tech 1", arr("gzdoom", "chocolate-doom"), "Strife data", arr("strife1.wad", "strife.wad"), DOOM_MODS));
        games.add(game("chex", "Chex Quest", "Doom / id Tech 1", arr("gzdoom"), "Chex Quest data", arr("chex.wad", "chexquest.wad", "chex3.wad"), DOOM_MODS));
        games.add(game("hacx", "Hacx", "Doom / id Tech 1", arr("gzdoom"), "Hacx standalone IWAD", arr("hacx.wad"), DOOM_MODS));
        games.add(game("quake1-enhanced", "Quake Enhanced", "Quake · KEX rerelease", "fteqw",
                "Quake Enhanced / KEX rerelease data. Import the complete rerelease directory (not only id1/), including id1/pak0.pak and QuakeEX.kpf.",
                arr("id1/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake1", "Quake", "Quake", arr("fteqw", "quakespasm", "darkplaces"), "Quake id1 game data", arr("id1/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake1-hipnotic", "Quake: Scourge of Armagon", "Quake I mission pack", arr("fteqw", "quakespasm", "darkplaces"), "Hipnotic mission pack data", arr("hipnotic/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake1-rogue", "Quake: Dissolution of Eternity", "Quake I mission pack", arr("fteqw", "quakespasm", "darkplaces"), "Rogue mission pack data", arr("rogue/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake2", "Quake II (classic)", "Quake II", arr("yamagi", "fteqw"), "Classic Quake II 3.21 retail data; Quake II Enhanced / rerelease uses a separate Q2REPRO engine and is not supported by the classic Yamagi Core.", arr("baseq2/pak1.pak"), QUAKE2_MODS));
        games.add(game("quake2-enhanced", "Quake II Enhanced", "Quake II · KEX rerelease", "q2repro", "Quake II Enhanced / 2023 rerelease data; the single baseq2/pak0.pak archive is required. A rerelease/baseq2 source folder is also accepted.", arr("baseq2/pak0.pak", "rerelease/baseq2/pak0.pak"), QUAKE2_MODS));
        games.add(game("quake2-xatrix", "Quake II: The Reckoning", "Quake II mission pack", arr("yamagi", "fteqw"), "Xatrix mission pack data", arr("xatrix/pak0.pak"), QUAKE2_MODS));
        games.add(game("quake2-rogue", "Quake II: Ground Zero", "Quake II mission pack", arr("yamagi", "fteqw"), "Rogue mission pack data", arr("rogue/pak0.pak"), QUAKE2_MODS));
        games.add(game("quake3", "Quake III Arena", "Quake III", arr("ioquake3", "fteqw"), "Quake III baseq3 game data", arr("baseq3/pak0.pk3"), QUAKE3_MODS));
        games.add(game("quake3-team-arena", "Quake III: Team Arena", "Quake III expansion", arr("ioquake3"), "Team Arena missionpack data", arr("missionpack/pak0.pk3"), QUAKE3_MODS));
        games.add(game("doom3", "DOOM 3", "id Tech 4", "dhewm3", "DOOM 3 retail 1.3.1 data; all nine base/pak000.pk4 through base/pak008.pk4 archives are required", arr("base/pak000.pk4"), Collections.emptyList()));
        games.add(game("doom3-roe", "DOOM 3: Resurrection of Evil", "id Tech 4 expansion", "dhewm3", "Resurrection of Evil data; all nine base packages and d3xp/pak000.pk4 plus pak001.pk4 are required", arr("d3xp/pak000.pk4"), Collections.emptyList()));
        games.add(game("doom3bfg", "DOOM 3 BFG Edition", "id Tech 4", "doom3bfg",
                "DOOM 3 BFG Edition retail data; BFG .resources containers and the complete base directory are required. Original DOOM 3 .pk4 data is not compatible.",
                arr("base/_common.resources"), Collections.emptyList()));
        games.add(game("quake4", "Quake 4", "id Tech 4", "quake4", "Quake 4 retail 1.4.2 data; q4base/pak001.pk4 through pak022.pk4 are required", arr("q4base/pak001.pk4"), Collections.emptyList()));
        games.add(game("outlast", "Outlast", "Unreal Engine 3", "outlast",
                "Requires the GOG Linux installation with Binaries/Linux/OLGame.x86_64, Engine/ and OLGame/. A Windows-only Binaries/Win32/OLGame.exe or Binaries/Win64/OLGame.exe is not compatible with this Linux runtime.",
                arr("Binaries/Linux/OLGame.x86_64"), Collections.emptyList()));
        games.add(game("jko", "Jedi Knight II: Jedi Outcast", "Jedi Knight", "openjk", "Jedi Outcast base assets", arr("base/assets0.pk3"), JEDI_MODS));
        games.add(game("jko-mp", "Jedi Knight II: Jedi Outcast Multiplayer", "Jedi Knight Multiplayer", "openjk-jko-mp",
                "Jedi Outcast retail data is detected, but the current OAgin Android OpenJK runtime does not contain a Jedi Outcast multiplayer client. Catalogue-only until a dedicated JK2 multiplayer client and its native modules are integrated.",
                arr("base/assets0.pk3"), Collections.emptyList()));
        games.add(game("jka", "Jedi Knight: Jedi Academy", "Jedi Knight", "openjk", "Jedi Academy base assets (Single Player)", arr("base/assets0.pk3"), JEDI_MODS));
        games.add(game("jka-mp", "Jedi Knight: Jedi Academy Multiplayer", "Jedi Knight Multiplayer", "openjk", "Jedi Academy base assets for the OpenJK multiplayer client", arr("base/assets0.pk3"), Collections.emptyList()));
        games.add(game("openarena", "OpenArena", "Quake III compatible", arr("ioquake3"), "OpenArena game data", arr("baseoa/pak0.pk3"), QUAKE3_MODS));
        BUILTIN_GAMES = Collections.unmodifiableList(new ArrayList<>(games));
        GAMES.addAll(games);
    }

    private GameCatalog() { }
    private static List<String> arr(String... values) { return Arrays.asList(values); }
    private static GameDefinition game(String id, String title, String family, String engine, String desc,
                                       List<String> patterns, List<String> mods) {
        return new GameDefinition(id, title, family, engine, desc, patterns, mods);
    }
    private static GameDefinition game(String id, String title, String family, List<String> engines, String desc,
                                       List<String> patterns, List<String> mods) {
        return new GameDefinition(id, title, family, engines, desc, patterns, mods);
    }

    public static synchronized List<GameDefinition> all() {
        return Collections.unmodifiableList(new ArrayList<>(GAMES));
    }

    public static synchronized GameDefinition byId(String id) {
        if (id == null) return null;
        for (GameDefinition game : GAMES) if (game.id.equals(id)) return game;
        return null;
    }

    /** True when at least one built-in or installed-Core catalogue entry names this engine. */
    public static synchronized boolean hasEngine(String engineId) {
        if (engineId == null || engineId.isEmpty()) return false;
        for (GameDefinition game : GAMES) if (game.supportsEngine(engineId)) return true;
        return false;
    }

    /**
     * Returns only titles that have both detected user-provided game data and at least
     * one verified, ready Android engine/Core. Empty Core-created folders are intentionally
     * absent from the game library.
     */
    public static synchronized List<GameDefinition> visibleInstalledGames(
            Map<String, String> detectedGames, Map<String, Boolean> readyEngines) {
        if (detectedGames == null || detectedGames.isEmpty()
                || readyEngines == null || readyEngines.isEmpty()) {
            return Collections.emptyList();
        }
        List<GameDefinition> installed = new ArrayList<>();
        for (GameDefinition game : GAMES) {
            if (!detectedGames.containsKey(game.id)) continue;
            boolean ready = false;
            for (String engineId : game.engineIds) {
                if (Boolean.TRUE.equals(readyEngines.get(engineId))) {
                    ready = true;
                    break;
                }
            }
            if (ready) installed.add(game);
        }
        return Collections.unmodifiableList(installed);
    }

    /**
     * Rebuilds dynamic game entries from installed Core metadata.
     * Built-in entries remain authoritative; a plugin or catalogue-only legacy Core may add
     * engine choices and data signatures, but cannot replace a built-in game's identity metadata.
     */
    public static synchronized void replaceCorePluginGames(List<GameDefinition> pluginGames) {
        Map<String, GameDefinition> merged = new LinkedHashMap<>();
        for (GameDefinition game : BUILTIN_GAMES) merged.put(game.id, game);
        if (pluginGames != null) {
            for (GameDefinition pluginGame : pluginGames) {
                if (pluginGame == null) continue;
                GameDefinition previous = merged.get(pluginGame.id);
                if (previous == null) {
                    merged.put(pluginGame.id, pluginGame);
                    continue;
                }
                List<String> engines = new ArrayList<>(previous.engineIds);
                for (String engine : pluginGame.engineIds) if (!engines.contains(engine)) engines.add(engine);
                List<String> patterns = new ArrayList<>(previous.dataPatterns);
                for (String pattern : pluginGame.dataPatterns) {
                    boolean exists = false;
                    for (String current : patterns) if (current.equalsIgnoreCase(pattern)) exists = true;
                    if (!exists) patterns.add(pattern);
                }
                List<String> extensions = new ArrayList<>(previous.modExtensions);
                for (String extension : pluginGame.modExtensions) {
                    boolean exists = false;
                    for (String current : extensions) if (current.equalsIgnoreCase(extension)) exists = true;
                    if (!exists) extensions.add(extension);
                }
                merged.put(previous.id, new GameDefinition(previous.id, previous.title, previous.family,
                        engines, previous.description, patterns, extensions));
            }
        }
        GAMES.clear();
        GAMES.addAll(merged.values());
    }

    public static List<GameDetectionResult> detectDetailed(List<StorageRepository.FileEntry> files) {
        return detectDetailed(files, JediGameDataInspector.uninspected(files));
    }

    public static List<GameDetectionResult> detectDetailed(List<StorageRepository.FileEntry> files,
                                                             JediGameDataInspector.Result jediResult) {
        if (jediResult == null) jediResult = JediGameDataInspector.uninspected(files);
        List<GameDetectionResult> results = new ArrayList<>();
        for (GameDefinition game : all()) {
            if (isJediGame(game.id)) {
                results.add(new GameDetectionResult(game, jediResult.statusFor(game.id),
                        jediResult.matchesFor(game.id), jediResult.noteFor(game.id)));
                continue;
            }
            List<String> matches = new ArrayList<>();
            boolean ambiguous = false;
            if ("quake1-enhanced".equals(game.id)) {
                for (StorageRepository.FileEntry file : files) {
                    if (file == null || file.directory) continue;
                    if (isQuakeEnhancedPak(files, file.relativePath, file.name)) {
                        String found = file.relativePath == null || file.relativePath.isEmpty() ? file.name : file.relativePath;
                        if (!matches.contains(found)) matches.add(found);
                    }
                }
                GameDetectionResult.Status status = matches.isEmpty()
                        ? GameDetectionResult.Status.NOT_DETECTED : GameDetectionResult.Status.DETECTED;
                String note = status == GameDetectionResult.Status.DETECTED
                        ? "Quake Enhanced rerelease data found with its matching QuakeEX.kpf or rerelease folder."
                        : "Quake Enhanced requires rerelease/id1/pak0.pak and its matching QuakeEX.kpf installation.";
                results.add(new GameDetectionResult(game, status, matches, note));
                continue;
            }
            for (StorageRepository.FileEntry file : files) {
                if (file == null || file.directory) continue;
                if ("quake1".equals(game.id) && isQuakeEnhancedPak(files, file.relativePath, file.name)) continue;
                String path = file.relativePath == null ? "" : file.relativePath.toLowerCase(Locale.ROOT).replace('\\', '/');
                if ("quake1-rogue".equals(game.id) || "quake2-rogue".equals(game.id)) {
                    if (game.matches(file.relativePath, file.name)) {
                        boolean quake2Context = hasPathSegmentContext(path, "quake2", "quakeii", "q2");
                        boolean quake1Context = !quake2Context && hasPathSegmentContext(path, "quake", "quake1", "quakei", "q1");
                        if (("quake1-rogue".equals(game.id) && quake1Context) ||
                                ("quake2-rogue".equals(game.id) && quake2Context)) {
                            String found = file.relativePath == null || file.relativePath.isEmpty() ? file.name : file.relativePath;
                            if (!matches.contains(found)) matches.add(found);
                        } else if (!quake1Context && !quake2Context) {
                            ambiguous = true;
                        }
                    }
                    continue;
                }
                if (game.matches(file.relativePath, file.name)) {
                    String found = file.relativePath == null || file.relativePath.isEmpty() ? file.name : file.relativePath;
                    if (!matches.contains(found)) matches.add(found);
                }
            }
            GameDetectionResult.Status status = !matches.isEmpty()
                    ? GameDetectionResult.Status.DETECTED
                    : (ambiguous ? GameDetectionResult.Status.AMBIGUOUS : GameDetectionResult.Status.NOT_DETECTED);
            String note = status == GameDetectionResult.Status.DETECTED
                    ? "Primary filename signature found; the engine must still validate the game data."
                    : (ambiguous ? ambiguityNote(game.id) : "No primary data signature found.");
            results.add(new GameDetectionResult(game, status, matches, note));
        }
        return Collections.unmodifiableList(results);
    }


    private static boolean isJediGame(String gameId) {
        return "jko".equals(gameId) || "jko-mp".equals(gameId) || "jka".equals(gameId) || "jka-mp".equals(gameId);
    }

    /**
     * Quake Enhanced is installed as a KEX rerelease tree (usually rerelease/id1),
     * not as a classic loose id1 install. Keep it out of the classic Quake profile.
     */
    private static boolean isQuakeEnhancedPak(List<StorageRepository.FileEntry> files,
                                               String relativePath, String fileName) {
        String path = relativePath == null || relativePath.isEmpty() ? fileName : relativePath;
        if (path == null) return false;
        String normalized = path.toLowerCase(Locale.ROOT).replace('\\', '/');
        if (!normalized.equals("id1/pak0.pak") && !normalized.endsWith("/id1/pak0.pak")) return false;

        String[] parts = normalized.split("/");
        for (String part : parts) if ("rerelease".equals(part)) return true;

        int id1Index = normalized.lastIndexOf("id1/pak0.pak");
        if (id1Index < 0) return false;
        String prefix = normalized.substring(0, id1Index);
        String expectedKpf = (prefix + "quakeex.kpf").toLowerCase(Locale.ROOT);
        if (files == null) return false;
        for (StorageRepository.FileEntry candidate : files) {
            if (candidate == null || candidate.directory) continue;
            String candidatePath = candidate.relativePath == null || candidate.relativePath.isEmpty()
                    ? candidate.name : candidate.relativePath;
            if (candidatePath != null
                    && candidatePath.replace('\\', '/').toLowerCase(Locale.ROOT).equals(expectedKpf)) return true;
        }
        return false;
    }

    private static boolean hasPathSegmentContext(String path, String... candidates) {
        if (path == null || path.isEmpty()) return false;
        String[] segments = path.split("/");
        for (String segment : segments) {
            String normalized = segment.replaceAll("[^a-z0-9]", "");
            for (String candidate : candidates) if (candidate.equals(normalized)) return true;
        }
        return false;
    }

    private static String ambiguityNote(String gameId) {
        if ("quake1-rogue".equals(gameId) || "quake2-rogue".equals(gameId)) {
            return "The 'rogue/pak0.pak' signature is shared by Quake I: Dissolution of Eternity and Quake II: Ground Zero. Keep it beneath a clearly named 'Quake' or 'Quake II' parent folder.";
        }
        return "Matching asset filename found, but the game identity is ambiguous. Add a parent folder that identifies the game.";
    }

    /** Build the library's detected-game map from the exact detailed scan result. */
    public static Map<String, String> detectFromResults(List<GameDetectionResult> results) {
        Map<String, String> found = new LinkedHashMap<>();
        for (GameDetectionResult result : results) {
            if (result.isDetected() && !result.matchedFiles.isEmpty()) {
                found.put(result.game.id, result.matchedFiles.get(0));
            }
        }
        return found;
    }

    /** Backwards-compatible convenience map used by callers without content access. */
    public static Map<String, String> detect(List<StorageRepository.FileEntry> files) {
        return detectFromResults(detectDetailed(files));
    }
}
