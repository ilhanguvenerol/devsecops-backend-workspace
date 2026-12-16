package com.devsecops.webhook.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.Data;

@Data
@JsonIgnoreProperties(ignoreUnknown = true)
public class PullRequestEvent {
    private String action;
    private PullRequest pull_request;
    private Repository repository;
}

