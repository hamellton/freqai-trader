package com.freqaitrader.control.api;

import com.freqaitrader.control.config.TraderProperties;
import com.freqaitrader.control.snapshot.BotSnapshot;
import com.freqaitrader.control.snapshot.BotSnapshotRepository;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/bots")
public class BotController {

	private final TraderProperties props;
	private final BotSnapshotRepository repository;

	public BotController(TraderProperties props, BotSnapshotRepository repository) {
		this.props = props;
		this.repository = repository;
	}

	/** Latest snapshot of every configured bot. */
	@GetMapping
	public List<BotSnapshot> latest() {
		return props.bots().stream()
				.map(b -> repository.findFirstByBotIdOrderByTakenAtDesc(b.id()))
				.flatMap(Optional::stream)
				.toList();
	}

	/** Snapshots of one bot over the last {@code hours} hours (max 30 days). */
	@GetMapping("/{botId}/snapshots")
	public List<BotSnapshot> history(@PathVariable String botId, @RequestParam(defaultValue = "24") int hours) {
		if (props.bots().stream().noneMatch(b -> b.id().equals(botId))) {
			throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Unknown bot " + botId);
		}
		int h = Math.clamp(hours, 1, 24 * 30);
		return repository.findByBotIdAndTakenAtAfterOrderByTakenAtAsc(botId,
				Instant.now().minus(Duration.ofHours(h)));
	}
}
