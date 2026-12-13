package com.freqaitrader.control.snapshot;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface BotSnapshotRepository extends JpaRepository<BotSnapshot, Long> {

	Optional<BotSnapshot> findFirstByBotIdOrderByTakenAtDesc(String botId);

	List<BotSnapshot> findByBotIdAndTakenAtAfterOrderByTakenAtAsc(String botId, Instant after);
}
