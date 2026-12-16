package com.devsecops.webhook.config;
import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;

@Data
@ConfigurationProperties(prefix = "webhook.gitea")
public class WebhookProperties {
    private String secret;
    private String allowedIps;
    private int timeoutSeconds;
}
