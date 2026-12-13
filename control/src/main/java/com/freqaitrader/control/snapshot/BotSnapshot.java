package com.freqaitrader.control.snapshot;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;

/** State of one bot at one moment, as read from its REST API. */
@Entity
@Table(name = "bot_snapshot")
public class BotSnapshot {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	private Long id;

	@Column(nullable = false)
	private String botId;

	@Column(nullable = false)
	private Instant takenAt;

	@Column(nullable = false)
	private boolean reachable;

	private String error;
	private String state;
	private Boolean dryRun;
	private String strategy;
	private BigDecimal balanceTotal;
	private BigDecimal startingCapital;
	private BigDecimal profitAllCoin;
	private BigDecimal profitAllPct;
	private Integer openTrades;
	private Integer closedTrades;
	private Integer winningTrades;
	private Integer losingTrades;
	private BigDecimal winrate;
	private BigDecimal maxDrawdown;

	protected BotSnapshot() {
	}

	public static BotSnapshot unreachable(String botId, Instant at, String error) {
		var s = new BotSnapshot();
		s.botId = botId;
		s.takenAt = at;
		s.reachable = false;
		s.error = error;
		return s;
	}

	public static BotSnapshot reachable(String botId, Instant at) {
		var s = new BotSnapshot();
		s.botId = botId;
		s.takenAt = at;
		s.reachable = true;
		return s;
	}

	public BotSnapshot config(String state, Boolean dryRun, String strategy) {
		this.state = state;
		this.dryRun = dryRun;
		this.strategy = strategy;
		return this;
	}

	public BotSnapshot balance(BigDecimal total, BigDecimal startingCapital) {
		this.balanceTotal = total;
		this.startingCapital = startingCapital;
		return this;
	}

	public BotSnapshot profit(BigDecimal coin, BigDecimal pct, Integer closed, Integer won, Integer lost,
			BigDecimal winrate, BigDecimal maxDrawdown) {
		this.profitAllCoin = coin;
		this.profitAllPct = pct;
		this.closedTrades = closed;
		this.winningTrades = won;
		this.losingTrades = lost;
		this.winrate = winrate;
		this.maxDrawdown = maxDrawdown;
		return this;
	}

	public BotSnapshot openTrades(Integer openTrades) {
		this.openTrades = openTrades;
		return this;
	}

	public Long getId() { return id; }
	public String getBotId() { return botId; }
	public Instant getTakenAt() { return takenAt; }
	public boolean isReachable() { return reachable; }
	public String getError() { return error; }
	public String getState() { return state; }
	public Boolean getDryRun() { return dryRun; }
	public String getStrategy() { return strategy; }
	public BigDecimal getBalanceTotal() { return balanceTotal; }
	public BigDecimal getStartingCapital() { return startingCapital; }
	public BigDecimal getProfitAllCoin() { return profitAllCoin; }
	public BigDecimal getProfitAllPct() { return profitAllPct; }
	public Integer getOpenTrades() { return openTrades; }
	public Integer getClosedTrades() { return closedTrades; }
	public Integer getWinningTrades() { return winningTrades; }
	public Integer getLosingTrades() { return losingTrades; }
	public BigDecimal getWinrate() { return winrate; }
	public BigDecimal getMaxDrawdown() { return maxDrawdown; }
}
