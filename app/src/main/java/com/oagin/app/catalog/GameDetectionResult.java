package com.oagin.app.catalog;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** A filename-signature result. It intentionally does not claim that all game assets are valid. */
public final class GameDetectionResult {
    public enum Status { DETECTED, AMBIGUOUS, NOT_DETECTED }

    public final GameDefinition game;
    public final Status status;
    public final List<String> matchedFiles;
    public final String note;

    public GameDetectionResult(GameDefinition game, Status status, List<String> matchedFiles, String note) {
        this.game = game;
        this.status = status;
        this.matchedFiles = Collections.unmodifiableList(new ArrayList<>(matchedFiles));
        this.note = note;
    }

    public boolean isDetected() { return status == Status.DETECTED; }
}
