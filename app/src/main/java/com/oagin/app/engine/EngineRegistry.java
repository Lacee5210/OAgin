package com.oagin.app.engine;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import com.oagin.app.engine.gzdoom.GzdoomRuntimeAdapter;
import com.oagin.app.engine.fteqw.FteqwRuntimeAdapter;
import com.oagin.app.engine.xash3d.Xash3dRuntimeAdapter;
import com.oagin.app.engine.openjk.OpenJkRuntimeAdapter;
import com.oagin.app.engine.chocolate.ChocolateDoomRuntimeAdapter;
import com.oagin.app.engine.uhexen2.UHexen2RuntimeAdapter;
import com.oagin.app.engine.serioussam.SeriousSamRuntimeAdapter;
import com.oagin.app.engine.quakespasm.QuakeSpasmRuntimeAdapter;
import com.oagin.app.engine.ioquake3.Ioquake3RuntimeAdapter;
import com.oagin.app.engine.dhewm3.Dhewm3RuntimeAdapter;
import com.oagin.app.engine.yamagi.YamagiRuntimeAdapter;
import com.oagin.app.engine.quake4.Quake4RuntimeAdapter;
import com.oagin.app.engine.doom3bfg.Doom3BfgRuntimeAdapter;

/** Single source of truth for engine metadata and their package-format capabilities. */
public final class EngineRegistry {
    private static final Map<String, EngineAdapter> ENGINES;

    static {
        Map<String, EngineAdapter> map = new LinkedHashMap<>();
        add(map, new GzdoomRuntimeAdapter());
        add(map, descriptor("zandronum", "Zandronum",
                new String[]{"doom1", "doom2", "freedoom", "finaldoom-tnt", "finaldoom-plutonia", "heretic", "hexen", "strife"},
                new String[]{"wad", "pk3", "pk7", "zip", "deh", "bex"}, "GPL-3.0",
                "https://zandronum.com/"));
        add(map, new ChocolateDoomRuntimeAdapter());
        add(map, new FteqwRuntimeAdapter());
        add(map, new Xash3dRuntimeAdapter());
        add(map, new QuakeSpasmRuntimeAdapter());
        add(map, descriptor("darkplaces", "DarkPlaces",
                new String[]{"quake1", "quake1-hipnotic", "quake1-rogue"}, new String[]{"pak", "pk3", "cfg", "bsp"}, "GPL-2.0-or-later",
                "https://github.com/DarkPlacesEngine/darkplaces"));
        add(map, new YamagiRuntimeAdapter());
        add(map, new Ioquake3RuntimeAdapter());
        add(map, new Dhewm3RuntimeAdapter());
        add(map, new Quake4RuntimeAdapter());
        // Dedicated BFG adapter: runtime readiness remains controlled by the package manifest and extracted ARM64 files.
        add(map, new Doom3BfgRuntimeAdapter());
        // Source-prepared compatibility runtime only. Native host and game-data adapter are not integrated yet.
        add(map, new EngineDescriptor("outlast", "Outlast / Whistleblower (source-prepared · catalogue only)",
                new String[]{"outlast", "outlast-whistleblower"}, new String[0],
                "MIT text present; upstream license metadata reconciliation required",
                "https://github.com/zwaetschge/outlast-android", 29,
                "Pinned clean-room x86-64-to-ARM64 Cranelift compatibility port identified. Upstream license metadata and SDL2 source dependency need review; JNI relocation, native ARM64 build, importer/launch adapter and device validation remain pending. Launch is disabled."));
        // This is a metadata-only candidate; the upstream PC executable hash and Black Edition compatibility must be verified locally.
        add(map, new EngineDescriptor("nfsmw", "Need for Speed: Most Wanted (2005) PC / Black Edition (catalogue only)",
                new String[]{"nfsmw2005"}, new String[0], "Upstream and dependency license audit required",
                "https://github.com/codepdbh/nfsmwpc-recompiled", 29,
                "An upstream PC Android ARM64 recompilation exists, but OAgin source integration, local code generation, SDL3/Vulkan/DXVK host integration and exact Black Edition executable compatibility remain pending."));
        add(map, new UHexen2RuntimeAdapter());
        add(map, new SeriousSamRuntimeAdapter());
        add(map, new OpenJkRuntimeAdapter());
        // The current Android bundle has JK2 SP and Jedi Academy SP/MP, but no JK2 MP binary.
        add(map, descriptor("openjk-jko-mp", "OpenJK (Jedi Outcast Multiplayer · catalogue only)",
                new String[]{"jko-mp"}, new String[0], "GPL-2.0",
                "https://github.com/JACoders/OpenJK"));
        ENGINES = Collections.unmodifiableMap(map);
    }

    private EngineRegistry() { }
    private static EngineDescriptor descriptor(String id, String name, String[] games, String[] extensions,
                                                String license, String url) {
        return new EngineDescriptor(id, name, games, extensions, license, url, 29);
    }
    private static void add(Map<String, EngineAdapter> map, EngineAdapter engine) { map.put(engine.id(), engine); }
    public static EngineAdapter get(String id) {
        // Preserve profiles created before the dedicated openQ4 adapter replaced the catalogue-only idtech4 descriptor.
        if ("idtech4".equals(id)) return ENGINES.get("quake4");
        return ENGINES.get(id);
    }
    public static Map<String, EngineAdapter> all() { return ENGINES; }
}
