package com.devsecops.webhook;

import com.devsecops.webhook.config.WebhookProperties;
import com.devsecops.webhook.controller.GiteaWebhookController;
import com.devsecops.webhook.event.PipelineTriggerEvent;
import com.devsecops.webhook.security.HmacSignatureValidator;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;
import org.springframework.test.web.servlet.MockMvc;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(GiteaWebhookController.class)
@RecordApplicationEvents
class GiteaWebhookControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ApplicationEvents applicationEvents;

    @MockBean
    private HmacSignatureValidator validator;

    @MockBean
    private WebhookProperties props;

    private static final String TEST_SECRET = "test-webhook-secret-key-2024";

    @Test
    @DisplayName("Valid webhook should publish event and return 200 OK")
    void validWebhook_shouldPublishEventAndReturn200() throws Exception {
        String payload = """
            {"ref":"refs/heads/main","after":"abc123"}
            """;
        String signature = generateHmac(payload, TEST_SECRET);

        when(props.getAllowedIps()).thenReturn("127.0.0.1");
        when(props.getSecret()).thenReturn(TEST_SECRET);
        when(validator.validate(anyString(), anyString(), anyString())).thenReturn(true);

        mockMvc.perform(post("/webhooks/gitea")
                .header("X-Gitea-Event", "push")
                .header("X-Gitea-Delivery", "evt-12345")
                .header("X-Hub-Signature-256", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload))
                .andExpect(status().isOk());

        assertThat(applicationEvents.stream(PipelineTriggerEvent.class).count()).isEqualTo(1);
    }

    @Test
    @DisplayName("Missing signature should return 401 Unauthorized")
    void missingSignature_shouldReturn401() throws Exception {
        when(props.getAllowedIps()).thenReturn("127.0.0.1");
        when(props.getSecret()).thenReturn(TEST_SECRET);
        when(validator.validate(anyString(), isNull(), eq(TEST_SECRET))).thenReturn(false);

        mockMvc.perform(post("/webhooks/gitea")
                .header("X-Gitea-Event", "push")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
                .andExpect(status().isUnauthorized());

        assertThat(applicationEvents.stream(PipelineTriggerEvent.class).count()).isZero();
    }

    @Test
    @DisplayName("Invalid signature should return 401 Unauthorized")
    void invalidSignature_shouldReturn401() throws Exception {
        when(props.getAllowedIps()).thenReturn("127.0.0.1");
        when(props.getSecret()).thenReturn(TEST_SECRET);
        when(validator.validate(anyString(), eq("sha256=invalidhash"), eq(TEST_SECRET))).thenReturn(false);

        mockMvc.perform(post("/webhooks/gitea")
                .header("X-Gitea-Event", "push")
                .header("X-Hub-Signature-256", "sha256=invalidhash")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
                .andExpect(status().isUnauthorized());

        assertThat(applicationEvents.stream(PipelineTriggerEvent.class).count()).isZero();
    }

    @Test
    @DisplayName("Unauthorized IP should return 403 Forbidden")
    void unauthorizedIp_shouldReturn403() throws Exception {
        when(props.getAllowedIps()).thenReturn("192.168.1.10");

        mockMvc.perform(post("/webhooks/gitea")
                .header("X-Gitea-Event", "push")
                .header("X-Gitea-Delivery", "evt-999")
                .header("X-Hub-Signature-256", "sha256=abc")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}")
                .remoteAddress("10.0.0.5"))
                .andExpect(status().isForbidden());
    }

    @Test
    @DisplayName("Allowed wildcard IP should return 200 OK")
    void allowedWildcardIp_shouldReturn200() throws Exception {
        String payload = """
            {"ref":"refs/heads/dev","after":"def456"}
            """;
        String signature = generateHmac(payload, TEST_SECRET);

        when(props.getAllowedIps()).thenReturn("192.168.1");
        when(props.getSecret()).thenReturn(TEST_SECRET);
        when(validator.validate(anyString(), anyString(), anyString())).thenReturn(true);

        mockMvc.perform(post("/webhooks/gitea")
                .header("X-Gitea-Event", "push")
                .header("X-Gitea-Delivery", "evt-wildcard")
                .header("X-Hub-Signature-256", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload)
                .remoteAddress("192.168.1.50"))
                .andExpect(status().isOk());
    }

    private String generateHmac(String payload, String secret) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        byte[] hash = mac.doFinal(payload.getBytes(StandardCharsets.UTF_8));
        return "sha256=" + java.util.HexFormat.of().formatHex(hash);
    }
}
