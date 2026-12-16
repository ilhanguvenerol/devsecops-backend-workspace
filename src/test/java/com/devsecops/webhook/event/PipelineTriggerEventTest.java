package com.devsecops.webhook.event;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class PipelineTriggerEventTest {

    @Test
    @DisplayName("Real Gitea push payload should extract branch and repository full_name")
    void realGiteaPushPayload_shouldParseBranchAndRepo() {
        String rawBody = """
                {
                  "ref": "refs/heads/main",
                  "after": "abc123",
                  "repository": {
                    "full_name": "devsecops/backend",
                    "name": "backend"
                  }
                }
                """;

        PipelineTriggerEvent event = new PipelineTriggerEvent(rawBody, "push", "deliv-1");

        assertThat(event.getBranch()).isEqualTo("main");
        assertThat(event.getRepoSlug()).isEqualTo("devsecops/backend");
        assertThat(event.getAction()).isNull();
    }

    @Test
    @DisplayName("Real Gitea pull_request payload should extract action and repository full_name")
    void realGiteaPullRequestPayload_shouldParseActionAndRepo() {
        String rawBody = """
                {
                  "action": "opened",
                  "pull_request": {
                    "title": "Add security scan",
                    "body": "Adds Trivy step"
                  },
                  "repository": {
                    "full_name": "devsecops/backend",
                    "name": "backend"
                  }
                }
                """;

        PipelineTriggerEvent event = new PipelineTriggerEvent(rawBody, "pull_request", "deliv-2");

        assertThat(event.getAction()).isEqualTo("opened");
        assertThat(event.getRepoSlug()).isEqualTo("devsecops/backend");
        assertThat(event.getBranch()).isNull();
    }

    @Test
    @DisplayName("Wrapped GiteaPayload format with camelCase fullName should remain compatible")
    void wrappedPayloadFormat_shouldRemainSupported() {
        String rawBody = """
                {
                  "repository": { "fullName": "org/legacy-repo" },
                  "push": { "ref": "refs/heads/release/1.0" },
                  "pull_request": { "action": "synchronized" }
                }
                """;

        PipelineTriggerEvent event = new PipelineTriggerEvent(rawBody, "push", "deliv-3");

        assertThat(event.getBranch()).isEqualTo("release/1.0");
        assertThat(event.getRepoSlug()).isEqualTo("org/legacy-repo");
        assertThat(event.getAction()).isEqualTo("synchronized");
    }

    @Test
    @DisplayName("Malformed or empty JSON should safely return null without throwing")
    void malformedOrBlankJson_shouldReturnNull() {
        PipelineTriggerEvent invalid = new PipelineTriggerEvent("{not-json", "push", "deliv-4");
        PipelineTriggerEvent blank = new PipelineTriggerEvent("   ", "push", "deliv-5");

        assertThat(invalid.getBranch()).isNull();
        assertThat(invalid.getRepoSlug()).isNull();
        assertThat(invalid.getAction()).isNull();

        assertThat(blank.getBranch()).isNull();
        assertThat(blank.getRepoSlug()).isNull();
        assertThat(blank.getAction()).isNull();
    }
}
