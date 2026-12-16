package com.devsecops.webhook.event;

import com.devsecops.webhook.dto.GiteaPayload;
import com.devsecops.webhook.dto.PullRequestEvent;
import com.devsecops.webhook.dto.PushEvent;
import com.devsecops.webhook.util.JacksonJsonParser;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public record PipelineTriggerEvent(
        String rawBody,
        String eventType,
        String eventId
) {
    private static final Logger log = LoggerFactory.getLogger(PipelineTriggerEvent.class);

    public String getBranch() {
        if (rawBody == null || rawBody.isBlank()) {
            return null;
        }
        try {
            PushEvent pushEvent = JacksonJsonParser.sharedMapper().readValue(rawBody, PushEvent.class);
            String ref = pushEvent.getRef();
            if (ref == null) {
                GiteaPayload payload = JacksonJsonParser.sharedMapper().readValue(rawBody, GiteaPayload.class);
                if (payload.getPush() != null) {
                    ref = payload.getPush().getRef();
                }
            }
            return ref != null && ref.startsWith("refs/heads/") ? ref.substring("refs/heads/".length()) : ref;
        } catch (Exception e) {
            log.warn("Failed to parse branch from webhook payload (eventType={}, eventId={})", eventType, eventId, e);
            return null;
        }
    }

    public String getRepoSlug() {
        if (rawBody == null || rawBody.isBlank()) {
            return null;
        }
        try {
            GiteaPayload payload = JacksonJsonParser.sharedMapper().readValue(rawBody, GiteaPayload.class);
            return payload.getRepository() != null ? payload.getRepository().getFullName() : null;
        } catch (Exception e) {
            log.warn("Failed to parse repository slug from webhook payload (eventType={}, eventId={})", eventType, eventId, e);
            return null;
        }
    }

    public String getAction() {
        if (rawBody == null || rawBody.isBlank()) {
            return null;
        }
        try {
            PullRequestEvent prEvent = JacksonJsonParser.sharedMapper().readValue(rawBody, PullRequestEvent.class);
            String action = prEvent.getAction();
            if (action == null) {
                GiteaPayload payload = JacksonJsonParser.sharedMapper().readValue(rawBody, GiteaPayload.class);
                if (payload.getPull_request() != null) {
                    action = payload.getPull_request().getAction();
                }
            }
            return action;
        } catch (Exception e) {
            log.warn("Failed to parse action from webhook payload (eventType={}, eventId={})", eventType, eventId, e);
            return null;
        }
    }
}
