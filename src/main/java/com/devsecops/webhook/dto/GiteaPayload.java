package com.devsecops.webhook.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.Data;

@Data
@JsonIgnoreProperties(ignoreUnknown = true)
public class GiteaPayload {
    private String eventId;
    private String eventType;
    private Repository repository;
    private PushEvent push;
    private PullRequestEvent pull_request;
}

