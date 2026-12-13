package com.freqaitrader.control.snapshot;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

import com.freqaitrader.control.bot.BotClients;
import com.freqaitrader.control.bot.FreqtradeClient;
import com.freqaitrader.control.config.TraderProperties;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class SnapshotServiceTest {

	@Test
	void unreachableBotIsRecordedNotThrown() {
		// Port 9 (discard) on localhost: connection refused immediately.
		var bot = new TraderProperties.Bot("ml", "http://127.0.0.1:9", "", "");
		var props = new TraderProperties(60_000, Duration.ofSeconds(2), List.of(bot));
		var at = Instant.parse("2026-12-13T12:00:00Z");
		var service = new SnapshotService(new BotClients(props), mock(BotSnapshotRepository.class),
				Clock.fixed(at, ZoneOffset.UTC));

		var snapshot = service.take(new FreqtradeClient(bot, RestClient.builder()));

		assertThat(snapshot.isReachable()).isFalse();
		assertThat(snapshot.getBotId()).isEqualTo("ml");
		assertThat(snapshot.getTakenAt()).isEqualTo(at);
		assertThat(snapshot.getError()).isNotBlank();
	}
}
