package com.devsecops.webhook.security;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

import static org.assertj.core.api.Assertions.assertThat;

class HmacSignatureValidatorTest {

    private final HmacSignatureValidator validator = new HmacSignatureValidator();
    private static final String SECRET = "test-webhook-secret-key-2024";

    @Test
    @DisplayName("Valid HMAC-SHA256 signature should pass validation")
    void validSignature_shouldReturnTrue() throws Exception {
        String payload = "{\"ref\":\"refs/heads/main\",\"after\":\"abc123\"}\n";
        String signature = sign(payload, SECRET);

        assertThat(validator.validate(payload, signature, SECRET)).isTrue();
    }

    @Test
    @DisplayName("Signature computed without trailing newline should fail for payload with newline")
    void mismatchedNewline_shouldReturnFalse() throws Exception {
        String payloadWithNewline = "{\"ref\":\"refs/heads/main\"}\n";
        String signatureWithoutNewline = sign("{\"ref\":\"refs/heads/main\"}", SECRET);

        assertThat(validator.validate(payloadWithNewline, signatureWithoutNewline, SECRET)).isFalse();
    }

    @Test
    @DisplayName("Tampered payload or wrong secret should fail validation")
    void wrongSecretOrTamperedPayload_shouldReturnFalse() throws Exception {
        String payload = "{\"ref\":\"refs/heads/main\"}";
        String signature = sign(payload, SECRET);

        assertThat(validator.validate(payload, signature, "wrong-secret")).isFalse();
        assertThat(validator.validate("{\"ref\":\"refs/heads/dev\"}", signature, SECRET)).isFalse();
    }

    @Test
    @DisplayName("Missing prefix, invalid hex, null or blank inputs should safely return false")
    void invalidOrNullInputs_shouldReturnFalse() throws Exception {
        String payload = "{}";
        String validSig = sign(payload, SECRET);

        assertThat(validator.validate(payload, null, SECRET)).isFalse();
        assertThat(validator.validate(payload, "invalid-prefix", SECRET)).isFalse();
        assertThat(validator.validate(payload, "sha256=not-valid-hex!", SECRET)).isFalse();
        assertThat(validator.validate(null, validSig, SECRET)).isFalse();
        assertThat(validator.validate(payload, validSig, null)).isFalse();
        assertThat(validator.validate(payload, validSig, "   ")).isFalse();
    }

    private String sign(String payload, String secret) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        byte[] hash = mac.doFinal(payload.getBytes(StandardCharsets.UTF_8));
        return "sha256=" + HexFormat.of().formatHex(hash);
    }
}
