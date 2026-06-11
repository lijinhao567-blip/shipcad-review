package com.shipcad.review.service;

public final class CadWorkerException extends IllegalStateException {
    private final String code;
    private final int statusCode;

    public CadWorkerException(String code, String message, int statusCode, Throwable cause) {
        super(code + ": " + message, cause);
        this.code = code;
        this.statusCode = statusCode;
    }

    public String code() {
        return code;
    }

    public int statusCode() {
        return statusCode;
    }
}
