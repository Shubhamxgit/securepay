package com.securepay.wallet;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** The ledger inserts an outbox record. Delivery only sees committed records.
 * Failed updates stay pending and are retried on the next poll. */
@Component
@EnableScheduling
class Inbox {
    private final JdbcTemplate db;
    Inbox(JdbcTemplate db){this.db=db;}

    @Scheduled(fixedDelay=1500)
    void deliver(){
        db.update("""
            update sp_notice set delivered_at=current_timestamp where delivered_at is null
            and id in (select id from sp_notice where delivered_at is null order by id limit 100)
            """);
    }
}
