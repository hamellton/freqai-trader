package com.freqaitrader.control.bot;

import com.freqaitrader.control.config.TraderProperties;
import java.util.List;
import java.util.Optional;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** One client per configured bot. */
@Component
public class BotClients {

	private final List<FreqtradeClient> clients;

	public BotClients(TraderProperties props) {
		var factory = new SimpleClientHttpRequestFactory();
		factory.setConnectTimeout(props.httpTimeout());
		factory.setReadTimeout(props.httpTimeout());
		this.clients = props.bots().stream()
				.map(bot -> new FreqtradeClient(bot, RestClient.builder().requestFactory(factory)))
				.toList();
	}

	public List<FreqtradeClient> all() {
		return clients;
	}

	public Optional<FreqtradeClient> byId(String botId) {
		return clients.stream().filter(c -> c.botId().equals(botId)).findFirst();
	}
}
