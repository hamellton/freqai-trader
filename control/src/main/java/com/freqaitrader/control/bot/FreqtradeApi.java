package com.freqaitrader.control.bot;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;

/** The parts of the Freqtrade REST API (/api/v1) the control service reads. Unknown fields are ignored. */
public final class FreqtradeApi {

	private FreqtradeApi() {
	}

	@JsonIgnoreProperties(ignoreUnknown = true)
	public record ShowConfig(
			String state,
			@JsonProperty("dry_run") Boolean dryRun,
			String strategy,
			@JsonProperty("bot_name") String botName) {
	}

	@JsonIgnoreProperties(ignoreUnknown = true)
	public record Balance(
			BigDecimal total,
			@JsonProperty("total_bot") BigDecimal totalBot,
			@JsonProperty("starting_capital") BigDecimal startingCapital) {

		/** Balance managed by this bot (dry-run wallet or the bot's share of the account). */
		public BigDecimal botTotal() {
			return totalBot != null ? totalBot : total;
		}
	}

	@JsonIgnoreProperties(ignoreUnknown = true)
	public record Profit(
			@JsonProperty("profit_all_coin") BigDecimal profitAllCoin,
			@JsonProperty("profit_all_percent") BigDecimal profitAllPercent,
			@JsonProperty("trade_count") Integer tradeCount,
			@JsonProperty("closed_trade_count") Integer closedTradeCount,
			@JsonProperty("winning_trades") Integer winningTrades,
			@JsonProperty("losing_trades") Integer losingTrades,
			BigDecimal winrate,
			@JsonProperty("max_drawdown") BigDecimal maxDrawdown) {
	}

	@JsonIgnoreProperties(ignoreUnknown = true)
	public record Count(Integer current, Integer max) {
	}
}
