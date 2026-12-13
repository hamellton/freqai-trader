package com.freqaitrader.control.snapshot;

import com.freqaitrader.control.bot.BotClients;
import com.freqaitrader.control.bot.FreqtradeClient;
import java.time.Clock;
import java.time.Instant;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

/** Polls every bot on a schedule and stores a snapshot; an unreachable bot is recorded, not skipped. */
@Service
public class SnapshotService {

	private static final Logger log = LoggerFactory.getLogger(SnapshotService.class);

	private final BotClients clients;
	private final BotSnapshotRepository repository;
	private final Clock clock;

	public SnapshotService(BotClients clients, BotSnapshotRepository repository, Clock clock) {
		this.clients = clients;
		this.repository = repository;
		this.clock = clock;
	}

	@Scheduled(initialDelay = 15_000, fixedDelayString = "${trader.snapshot-interval-ms}")
	public void pollAll() {
		clients.all().forEach(c -> repository.save(take(c)));
	}

	BotSnapshot take(FreqtradeClient client) {
		Instant now = clock.instant();
		try {
			var cfg = client.showConfig();
			var bal = client.balance();
			var profit = client.profit();
			var count = client.count();
			return BotSnapshot.reachable(client.botId(), now)
					.config(cfg.state(), cfg.dryRun(), cfg.strategy())
					.balance(bal.botTotal(), bal.startingCapital())
					.profit(profit.profitAllCoin(), profit.profitAllPercent(), profit.closedTradeCount(),
							profit.winningTrades(), profit.losingTrades(), profit.winrate(), profit.maxDrawdown())
					.openTrades(count.current());
		}
		catch (RuntimeException e) {
			log.warn("Bot {} unreachable: {}", client.botId(), e.toString());
			return BotSnapshot.unreachable(client.botId(), now, abbreviate(e.toString()));
		}
	}

	private static String abbreviate(String s) {
		return s.length() <= 1000 ? s : s.substring(0, 1000);
	}
}
