package com.devsecops.webhook.security;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

@Slf4j
@Component
public class HmacSignatureValidator {
    private static final String HMAC_ALGO = "HmacSHA256";
    private static final String HEX_PREFIX = "sha256=";

    public boolean validate(String payload, String signature, String secret) {
        if (payload == null || signature == null || secret == null || secret.isBlank()) {
            return false;
        }
        if (!signature.startsWith(HEX_PREFIX)) {
            return false;
        }

        String expectedHex = signature.substring(HEX_PREFIX.length());
        byte[] key = secret.getBytes(StandardCharsets.UTF_8);
        byte[] data = payload.getBytes(StandardCharsets.UTF_8);

        try {
            byte[] expectedBytes = java.util.HexFormat.of().parseHex(expectedHex);
            Mac mac = Mac.getInstance(HMAC_ALGO);
            mac.init(new SecretKeySpec(key, HMAC_ALGO));
            byte[] actualBytes = mac.doFinal(data);
            return MessageDigest.isEqual(actualBytes, expectedBytes);
        } catch (IllegalArgumentException e) {
            log.warn("Invalid HMAC signature format");
            return false;
        } catch (Exception e) {
            log.error("HMAC validation failed", e);
            return false;
        }
    }
}

