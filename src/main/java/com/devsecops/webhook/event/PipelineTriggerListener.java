package com.devsecops.webhook.event;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Slf4j
@Component
public class PipelineTriggerListener {
    @Async("webhookTaskExecutor")
    @EventListener
    public void onPipelineTrigger(PipelineTriggerEvent event) {
        log.info("Async processing: event={}, deliveryId={}, repo={}, branch={}, action={}", 
                event.eventType(), event.eventId(), event.getRepoSlug(), event.getBranch(), event.getAction());
    }
}
