package com.freqaitrader.control.bot;

import com.freqaitrader.control.bot.FreqtradeApi.Balance;
import com.freqaitrader.control.bot.FreqtradeApi.Count;
import com.freqaitrader.control.bot.FreqtradeApi.Profit;
import com.freqaitrader.control.bot.FreqtradeApi.ShowConfig;
import com.freqaitrader.control.config.TraderProperties;
import org.springframework.web.client.RestClient;

/** REST client for one Freqtrade bot (HTTP Basic auth, read-only calls for now). */
public class FreqtradeClient {

	private final String botId;
	private final RestClient http;

	public FreqtradeClient(TraderProperties.Bot bot, RestClient.Builder builder) {
		this.botId = bot.id();
		this.http = builder
				.baseUrl(bot.baseUrl() + "/api/v1")
				.defaultHeaders(h -> {
					if (bot.username() != null && !bot.username().isBlank()) {
						h.setBasicAuth(bot.username(), bot.password());
					}
				})
				.build();
	}

	public String botId() {
		return botId;
	}

	public ShowConfig showConfig() {
		return http.get().uri("/show_config").retrieve().body(ShowConfig.class);
	}

	public Balance balance() {
		return http.get().uri("/balance").retrieve().body(Balance.class);
	}

	public Profit profit() {
		return http.get().uri("/profit").retrieve().body(Profit.class);
	}

	public Count count() {
		return http.get().uri("/count").retrieve().body(Count.class);
	}
}
