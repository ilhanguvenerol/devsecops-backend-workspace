package com.devsecops.webhook.controller;
import com.devsecops.webhook.config.WebhookProperties;
import com.devsecops.webhook.event.PipelineTriggerEvent;
import com.devsecops.webhook.security.HmacSignatureValidator;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import jakarta.servlet.http.HttpServletRequest;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import static org.springframework.http.HttpStatus.*;

@Slf4j
@RestController
@RequestMapping("/webhooks/gitea")
@RequiredArgsConstructor
public class GiteaWebhookController {
    private final HmacSignatureValidator validator;
    private final ApplicationEventPublisher eventPublisher;
    private final WebhookProperties props;

    @PostMapping
    public ResponseEntity<Void> handleWebhook(HttpServletRequest request) {
        String rawBody = readRawBody(request);
        String signature = request.getHeader("X-Hub-Signature-256");
        String senderIp = request.getRemoteAddr();

        if (!isIpAllowed(senderIp)) {
            log.warn("Webhook rejected: unauthorized IP {}", senderIp);
            return ResponseEntity.status(FORBIDDEN).build();
        }

        if (!validator.validate(rawBody, signature, props.getSecret())) {
            log.warn("Webhook rejected: invalid signature");
            return ResponseEntity.status(UNAUTHORIZED).build();
        }

        String eventType = request.getHeader("X-Gitea-Event");
        String eventId = request.getHeader("X-Gitea-Delivery");
        eventPublisher.publishEvent(new PipelineTriggerEvent(rawBody, eventType, eventId));
        return ResponseEntity.ok().build();
    }

    private boolean isIpAllowed(String ip) {
        String allowed = props.getAllowedIps();
        if (allowed == null || allowed.isBlank()) return true;
        if (ip == null || ip.isBlank()) return false;
        return Arrays.stream(allowed.split(","))
                .map(String::trim)
                .filter(entry -> !entry.isEmpty())
                .map(entry -> entry.endsWith(".") ? entry.substring(0, entry.length() - 1) : entry)
                .anyMatch(allowedIp -> ip.equals(allowedIp) || ip.startsWith(allowedIp + "."));
    }

    private String readRawBody(HttpServletRequest request) {
        try {
            return new String(request.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
