package com.devsecops;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class DevsecopsBackendApplication {
    public static void main(String[] args) {
        SpringApplication.run(DevsecopsBackendApplication.class, args);
    }
}
