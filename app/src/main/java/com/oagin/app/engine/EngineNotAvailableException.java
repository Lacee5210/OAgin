package com.oagin.app.engine;

public final class EngineNotAvailableException extends Exception {
    private static final long serialVersionUID = 1L;
    public EngineNotAvailableException(String message) { super(message); }
    public EngineNotAvailableException(String message, Throwable cause) { super(message, cause); }
}
