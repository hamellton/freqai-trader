package com.freqaitrader.control.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/** Bots the control service watches, from the {@code trader.*} settings. */
@Validated
@ConfigurationProperties("trader")
public record TraderProperties(
		long snapshotIntervalMs,
		Duration httpTimeout,
		@NotEmpty @Valid List<Bot> bots) {

	public record Bot(@NotBlank String id, @NotBlank String baseUrl, String username, String password) {
	}
}
