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
    private static final List<GameDefinition> GAMES;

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
        games.add(game("quake1", "Quake", "Quake", arr("fteqw", "quakespasm", "darkplaces"), "Quake id1 game data", arr("id1/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake1-hipnotic", "Quake: Scourge of Armagon", "Quake I mission pack", arr("fteqw", "quakespasm", "darkplaces"), "Hipnotic mission pack data", arr("hipnotic/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake1-rogue", "Quake: Dissolution of Eternity", "Quake I mission pack", arr("fteqw", "quakespasm", "darkplaces"), "Rogue mission pack data", arr("rogue/pak0.pak"), QUAKE1_MODS));
        games.add(game("quake2", "Quake II", "Quake II", arr("yamagi", "fteqw"), "Quake II baseq2 game data", arr("baseq2/pak0.pak"), QUAKE2_MODS));
        games.add(game("quake2-xatrix", "Quake II: The Reckoning", "Quake II mission pack", arr("yamagi", "fteqw"), "Xatrix mission pack data", arr("xatrix/pak0.pak"), QUAKE2_MODS));
        games.add(game("quake2-rogue", "Quake II: Ground Zero", "Quake II mission pack", arr("yamagi", "fteqw"), "Rogue mission pack data", arr("rogue/pak0.pak"), QUAKE2_MODS));
        games.add(game("quake3", "Quake III Arena", "Quake III", arr("ioquake3", "fteqw"), "Quake III baseq3 game data", arr("baseq3/pak0.pk3"), QUAKE3_MODS));
        games.add(game("quake3-team-arena", "Quake III: Team Arena", "Quake III expansion", arr("ioquake3"), "Team Arena missionpack data", arr("missionpack/pak0.pk3"), QUAKE3_MODS));
        games.add(game("doom3", "DOOM 3", "id Tech 4", "dhewm3", "DOOM 3 retail 1.3.1 data; all nine base/pak000.pk4 through base/pak008.pk4 archives are required", arr("base/pak000.pk4"), Collections.emptyList()));
        games.add(game("doom3-roe", "DOOM 3: Resurrection of Evil", "id Tech 4 expansion", "dhewm3", "Resurrection of Evil data; all nine base packages and d3xp/pak000.pk4 plus pak001.pk4 are required", arr("d3xp/pak000.pk4"), Collections.emptyList()));
        games.add(game("quake4", "Quake 4", "id Tech 4", "idtech4", "Quake 4 game data", arr("q4base/pak001.pk4", "q4base/pak000.pk4"), IDTECH4_MODS));
        games.add(game("jko", "Jedi Knight II: Jedi Outcast", "Jedi Knight", "openjk", "Jedi Outcast base assets", arr("base/assets0.pk3"), JEDI_MODS));
        games.add(game("jko-mp", "Jedi Outcast Multiplayer", "Jedi Knight multiplayer", "jk2mv",
                "Jedi Outcast 1.02/1.03/1.04 multiplayer; the original base/assets0.pk3, assets1.pk3, assets2.pk3 and assets5.pk3 files are required.",
                arr("base/assets0.pk3", "base/assets1.pk3", "base/assets2.pk3", "base/assets5.pk3"), JEDI_MODS));
        games.add(game("jka", "Jedi Knight: Jedi Academy", "Jedi Knight", "openjk", "Jedi Academy base assets", arr("base/assets0.pk3"), JEDI_MODS));
        games.add(game("jka-mp", "Jedi Academy Multiplayer", "Jedi Knight multiplayer", "openjk",
                "Jedi Academy multiplayer data; base/assets0.pk3 through base/assets3.pk3 are required",
                arr("base/assets0.pk3", "base/assets1.pk3", "base/assets2.pk3", "base/assets3.pk3"), JEDI_MODS));
        games.add(game("openarena", "OpenArena", "Quake III compatible", arr("ioquake3"), "OpenArena game data", arr("baseoa/pak0.pk3"), QUAKE3_MODS));
        GAMES = Collections.unmodifiableList(games);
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

    public static List<GameDefinition> all() { return GAMES; }

    public static GameDefinition byId(String id) {
        if (id == null) return null;
        for (GameDefinition game : GAMES) if (game.id.equals(id)) return game;
        return null;
    }

    public static List<GameDetectionResult> detectDetailed(List<StorageRepository.FileEntry> files) {
        List<GameDetectionResult> results = new ArrayList<>();
        for (GameDefinition game : GAMES) {
            List<String> matches = new ArrayList<>();
            boolean ambiguous = false;
            for (StorageRepository.FileEntry file : files) {
                if (file == null || file.directory) continue;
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
                if (("jko".equals(game.id) || "jko-mp".equals(game.id)) && !hasJediTitleContext(path, "outcast", "jko", "jk2",
                        "jedioutcast", "jediknightii", "jediknight2")) {
                    if (game.matches(file.relativePath, file.name)) ambiguous = true;
                    continue;
                }
                if (("jka".equals(game.id) || "jka-mp".equals(game.id)) && !hasJediTitleContext(path, "academy", "jka",
                        "jediacademy", "jediknightacademy", "jediknightjediacademy")) {
                    if (game.matches(file.relativePath, file.name)) ambiguous = true;
                    continue;
                }
                if (game.matches(file.relativePath, file.name)) {
                    String found = file.relativePath == null || file.relativePath.isEmpty() ? file.name : file.relativePath;
                    if (!matches.contains(found)) matches.add(found);
                }
            }
            if ("jko-mp".equals(game.id) && !hasCompleteJediMpAssets(matches,
                    "assets0.pk3", "assets1.pk3", "assets2.pk3", "assets5.pk3")) {
                if (!matches.isEmpty()) ambiguous = true;
                matches.clear();
            }
            if ("jka-mp".equals(game.id) && !hasCompleteJediMpAssets(matches,
                    "assets0.pk3", "assets1.pk3", "assets2.pk3", "assets3.pk3")) {
                if (!matches.isEmpty()) ambiguous = true;
                matches.clear();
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



    private static boolean hasCompleteJediMpAssets(List<String> matches, String... requiredAssets) {
        List<String> required = Arrays.asList(requiredAssets);
        java.util.Map<String, java.util.Set<String>> foundByBase = new java.util.HashMap<>();
        for (String value : matches) {
            String path = value == null ? "" : value.toLowerCase(Locale.ROOT).replace('\\', '/');
            int marker = path.lastIndexOf("/base/");
            if (marker < 0) continue;
            String candidatePrefix = path.substring(0, marker + 6);
            String filename = path.substring(marker + 6);
            if (!required.contains(filename)) continue;
            foundByBase.computeIfAbsent(candidatePrefix, ignored -> new java.util.HashSet<>()).add(filename);
        }
        for (java.util.Set<String> found : foundByBase.values()) {
            if (found.containsAll(required)) return true;
        }
        return false;
    }

    private static boolean hasJediTitleContext(String path, String... candidates) {
        if (path == null || path.isEmpty()) return false;
        String[] segments = path.split("/");
        for (String segment : segments) {
            String normalized = segment.replaceAll("[^a-z0-9]", "");
            for (String candidate : candidates) {
                if (candidate.equals(normalized) || normalized.contains(candidate)) return true;
            }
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
        if ("jko-mp".equals(gameId)) {
            return "Jedi Outcast Multiplayer needs all four original base assets (assets0, assets1, assets2 and assets5) in the same clearly named Jedi Knight II/Outcast installation.";
        }
        if ("jka-mp".equals(gameId)) {
            return "Jedi Academy Multiplayer needs assets0.pk3 through assets3.pk3 together in the same clearly named Jedi Academy installation.";
        }
        if ("jko".equals(gameId) || "jka".equals(gameId)) {
            return "Matching Jedi asset filename found, but Outcast and Academy share asset names. Keep the data under a clearly named 'Jedi Knight II'/'Outcast'/'jko' or 'Jedi Academy'/'jka' folder.";
        }
        if ("quake1-rogue".equals(gameId) || "quake2-rogue".equals(gameId)) {
            return "The 'rogue/pak0.pak' signature is shared by Quake I: Dissolution of Eternity and Quake II: Ground Zero. Keep it beneath a clearly named 'Quake' or 'Quake II' parent folder.";
        }
        return "Matching asset filename found, but the game identity is ambiguous. Add a parent folder that identifies the game.";
    }

    /** Backwards-compatible convenience map used by the library UI. */
    public static Map<String, String> detect(List<StorageRepository.FileEntry> files) {
        Map<String, String> found = new LinkedHashMap<>();
        for (GameDetectionResult result : detectDetailed(files)) {
            if (result.isDetected() && !result.matchedFiles.isEmpty()) {
                found.put(result.game.id, result.matchedFiles.get(0));
            }
        }
        return found;
    }
}
