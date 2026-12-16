package com.devsecops.webhook.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.Data;

import java.util.List;

@Data
@JsonIgnoreProperties(ignoreUnknown = true)
public class PushEvent {
    private String ref;
    private String before;
    private String after;
    private List<Commit> commits;
    private Repository repository;
    private Boolean created;
    private Boolean deleted;
    private Pusher pusher;
}

