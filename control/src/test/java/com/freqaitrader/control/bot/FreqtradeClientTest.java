package com.freqaitrader.control.bot;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import com.freqaitrader.control.config.TraderProperties;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class FreqtradeClientTest {

	private final RestClient.Builder builder = RestClient.builder();
	private final MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
	private final FreqtradeClient client = new FreqtradeClient(
			new TraderProperties.Bot("ml", "http://bot-ml:8080", "user", "pass"), builder);

	@Test
	void readsConfigWithBasicAuthAndIgnoresUnknownFields() {
		server.expect(requestTo("http://bot-ml:8080/api/v1/show_config"))
				.andExpect(header("Authorization", "Basic dXNlcjpwYXNz"))
				.andRespond(withSuccess("""
						{"state":"running","dry_run":true,"strategy":"FreqaiLgbmV1","bot_name":"ml-dryrun",
						 "something_new":42}""", MediaType.APPLICATION_JSON));

		var cfg = client.showConfig();

		assertThat(cfg.state()).isEqualTo("running");
		assertThat(cfg.dryRun()).isTrue();
		assertThat(cfg.strategy()).isEqualTo("FreqaiLgbmV1");
		server.verify();
	}

	@Test
	void prefersBotBalanceOverAccountTotal() {
		server.expect(requestTo("http://bot-ml:8080/api/v1/balance"))
				.andRespond(withSuccess("""
						{"total":1500.5,"total_bot":1000.25,"starting_capital":1000}""",
						MediaType.APPLICATION_JSON));

		assertThat(client.balance().botTotal()).isEqualByComparingTo(new BigDecimal("1000.25"));
	}

	@Test
	void readsProfit() {
		server.expect(requestTo("http://bot-ml:8080/api/v1/profit"))
				.andRespond(withSuccess("""
						{"profit_all_coin":-12.5,"profit_all_percent":-1.25,"closed_trade_count":4,
						 "winning_trades":1,"losing_trades":3,"winrate":0.25,"max_drawdown":0.031}""",
						MediaType.APPLICATION_JSON));

		var p = client.profit();

		assertThat(p.profitAllCoin()).isEqualByComparingTo("-12.5");
		assertThat(p.closedTradeCount()).isEqualTo(4);
		assertThat(p.winrate()).isEqualByComparingTo("0.25");
	}
}
