package com.oagin.app.mods;

import com.oagin.app.catalog.GameDefinition;
import com.oagin.app.catalog.GameDetectionResult;
import com.oagin.app.engine.EngineAdapter;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Performs a deterministic pre-launch audit without invoking a native engine.
 * A successful audit means the selected data/profile metadata is internally consistent;
 * it does not mean gameplay is available or that a mod is guaranteed to work.
 */
public final class LaunchReadinessAnalyzer {
    public enum Severity { BLOCKER, WARNING, INFO }

    public static final class ModItem {
        public final String id;
        public final String name;
        public final String extension;
        public final boolean enabled;
        public final String validation;
        public final String uri;
        public final int loadOrder;

        public ModItem(String id, String name, String extension, boolean enabled,
                       String validation, String uri, int loadOrder) {
            this.id = clean(id);
            this.name = clean(name);
            this.extension = clean(extension).toLowerCase(Locale.ROOT);
            this.enabled = enabled;
            this.validation = clean(validation).toUpperCase(Locale.ROOT);
            this.uri = clean(uri);
            this.loadOrder = loadOrder;
        }
    }

    public static final class Issue {
        public final Severity severity;
        public final String code;
        public final String message;

        Issue(Severity severity, String code, String message) {
            this.severity = severity;
            this.code = code;
            this.message = message;
        }
    }

    public static final class Report {
        public final List<Issue> issues;
        public final int enabledMods;
        public final int extensionCompatibleMods;
        public final boolean metadataConsistent;
        public final boolean runtimeAvailable;

        Report(List<Issue> issues, int enabledMods, int extensionCompatibleMods,
               boolean metadataConsistent, boolean runtimeAvailable) {
            this.issues = Collections.unmodifiableList(new ArrayList<>(issues));
            this.enabledMods = enabledMods;
            this.extensionCompatibleMods = extensionCompatibleMods;
            this.metadataConsistent = metadataConsistent;
            this.runtimeAvailable = runtimeAvailable;
        }

        public int count(Severity severity) {
            int result = 0;
            for (Issue issue : issues) if (issue.severity == severity) result++;
            return result;
        }

        public boolean hasBlockers() { return count(Severity.BLOCKER) > 0; }
        public boolean canLaunch() { return !hasBlockers() && runtimeAvailable; }

        public String headline() {
            if (!runtimeAvailable) return "Blocked — Android engine runtime is not installed";
            if (hasBlockers()) return "Blocked — resolve the listed issues first";
            if (count(Severity.WARNING) > 0) return "Review recommended — warnings found";
            return "Pre-launch checks passed";
        }
    }

    private LaunchReadinessAnalyzer() { }

    public static Report analyze(GameDefinition game, EngineAdapter engine,
                                 GameDetectionResult gameData, List<ModItem> mods) {
        return analyze(game, engine, gameData, mods, engine != null && engine.isRuntimeBundled());
    }

    /**
     * UI callers may pass a previously checked runtime flag so this metadata audit
     * does not synchronously hash/load native libraries on the Android main thread.
     */
    public static Report analyze(GameDefinition game, EngineAdapter engine,
                                 GameDetectionResult gameData, List<ModItem> mods,
                                 boolean runtimeAvailable) {
        List<Issue> issues = new ArrayList<>();
        int enabled = 0;
        int compatible = 0;
        boolean metadataConsistent = true;
        runtimeAvailable = engine != null && runtimeAvailable;

        if (game == null) {
            add(issues, Severity.BLOCKER, "NO_GAME", "No game is selected.");
            metadataConsistent = false;
        }
        if (engine == null) {
            add(issues, Severity.BLOCKER, "NO_ENGINE", "No engine is registered for the selected profile.");
            metadataConsistent = false;
        } else if (game != null) {
            if (!game.supportsEngine(engine.id())) {
                add(issues, Severity.BLOCKER, "ENGINE_NOT_ALLOWED",
                        "The selected engine is not listed as an option for this game.");
                metadataConsistent = false;
            }
            if (!engine.supportsGame(game.id)) {
                add(issues, Severity.BLOCKER, "ENGINE_GAME_MISMATCH",
                        "The selected engine does not declare support for this game ID.");
                metadataConsistent = false;
            }
        }

        if (gameData != null && game != null && gameData.game != null
                && !game.id.equals(gameData.game.id)) {
            add(issues, Severity.BLOCKER, "GAME_DATA_WRONG_TITLE",
                    "The detected data signature belongs to a different game than the selected profile.");
            metadataConsistent = false;
        } else if (gameData == null || gameData.status == GameDetectionResult.Status.NOT_DETECTED) {
            add(issues, Severity.BLOCKER, "GAME_DATA_MISSING",
                    "No known primary game-data file was detected. Import the original game data and scan again.");
            metadataConsistent = false;
        } else if (gameData.status == GameDetectionResult.Status.AMBIGUOUS) {
            add(issues, Severity.BLOCKER, "GAME_DATA_AMBIGUOUS", gameData.note);
            metadataConsistent = false;
        } else {
            add(issues, Severity.INFO, "GAME_DATA_SIGNATURE",
                    "A known filename signature was found. This does not validate the complete game installation.");
        }

        if (!runtimeAvailable) {
            add(issues, Severity.BLOCKER, "RUNTIME_NOT_INSTALLED",
                    engine == null ? "The required Android engine runtime is unavailable."
                            : engine.displayName() + " is catalogued, but its Android runtime is not bundled in this build.");
        }

        Set<String> seenIds = new HashSet<>();
        Set<String> seenUris = new HashSet<>();
        if (mods != null) {
            for (ModItem mod : mods) {
                if (mod == null || !mod.enabled) continue;
                enabled++;
                String label = mod.name.isEmpty() ? "Unnamed add-on" : mod.name;
                if (mod.id.isEmpty() || !seenIds.add(mod.id)) {
                    add(issues, Severity.BLOCKER, "DUPLICATE_MOD_ID", label + ": duplicate or missing mod identifier.");
                    metadataConsistent = false;
                }
                if (mod.uri.isEmpty()) {
                    add(issues, Severity.BLOCKER, "MOD_SOURCE_MISSING", label + ": source document reference is missing; re-import this file.");
                    metadataConsistent = false;
                } else if (!seenUris.add(mod.uri)) {
                    add(issues, Severity.BLOCKER, "DUPLICATE_MOD_SOURCE", label + ": the same source document is registered more than once.");
                    metadataConsistent = false;
                }
                String actualExtension = FileNameUtils.extensionOf(mod.name);
                if (!actualExtension.isEmpty() && !mod.extension.isEmpty()
                        && !actualExtension.equalsIgnoreCase(mod.extension)) {
                    add(issues, Severity.BLOCKER, "MOD_EXTENSION_MISMATCH",
                            label + ": stored extension metadata does not match the selected filename.");
                    metadataConsistent = false;
                }
                String effectiveExtension = actualExtension.isEmpty() ? mod.extension : actualExtension;
                if (engine == null || !engine.supportsModExtension(effectiveExtension)) {
                    add(issues, Severity.BLOCKER, "MOD_EXTENSION_UNSUPPORTED",
                            label + ": file type ." + (effectiveExtension.isEmpty() ? "(unknown)" : effectiveExtension)
                                    + " is not declared as supported by the selected engine.");
                    metadataConsistent = false;
                } else {
                    compatible++;
                }
                if ("INVALID".equals(mod.validation) || "UNSUPPORTED".equals(mod.validation)) {
                    add(issues, Severity.BLOCKER, "MOD_FILE_INVALID",
                            label + ": import inspection marked this file as invalid or unsupported. Remove and re-import it.");
                    metadataConsistent = false;
                } else if ("NOT_CHECKED".equals(mod.validation) || mod.validation.isEmpty()) {
                    add(issues, Severity.WARNING, "MOD_NOT_INSPECTED",
                            label + ": this file has not been inspected. Re-import it to check its header.");
                } else if ("FORMAT_ONLY".equals(mod.validation)) {
                    add(issues, Severity.WARNING, "MOD_FORMAT_ONLY",
                            label + ": only the extension was checked; file contents and script compatibility remain unverified.");
                } else if (!"VERIFIED_HEADER".equals(mod.validation)) {
                    add(issues, Severity.WARNING, "MOD_VALIDATION_UNKNOWN",
                            label + ": the stored inspection state is not recognized by this OAgin version.");
                }
            }
        }

        if (enabled == 0) {
            add(issues, Severity.INFO, "NO_ACTIVE_MODS", "No add-ons are enabled for this profile.");
        }
        return new Report(issues, enabled, compatible, metadataConsistent, runtimeAvailable);
    }

    private static void add(List<Issue> issues, Severity severity, String code, String message) {
        issues.add(new Issue(severity, code, message == null || message.trim().isEmpty() ? code : message));
    }

    private static String clean(String value) { return value == null ? "" : value.trim(); }
}
