package com.securepay.wallet;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestExecutionListeners;
import org.springframework.test.context.support.DependencyInjectionTestExecutionListener;
import static org.junit.jupiter.api.Assertions.*;

@ActiveProfiles("test")
@TestExecutionListeners(DependencyInjectionTestExecutionListener.class)
@SpringBootTest(properties={
    "spring.datasource.url=jdbc:h2:mem:held_model_test;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
    "spring.datasource.driver-class-name=org.h2.Driver",
    "spring.datasource.username=sa","spring.datasource.password=",
    "RISK_MODE=REQUIRED","RISK_URL=http://127.0.0.1:1","RISK_TIMEOUT_MS=100"
})
class HeldPaymentTest {
    @Autowired JdbcTemplate db;
    @Autowired Ledger ledger;

    @Test void unavailableScorerHoldsWithoutMovingBalancesAndReplayIsIdempotent(){
        db.update("insert into sp_user(id,email,display_name,password_hash,user_role) values(?,?,?,?,?)",
            "held-a","held-a@example.invalid","A","unused","USER");
        db.update("insert into sp_user(id,email,display_name,password_hash,user_role) values(?,?,?,?,?)",
            "held-b","held-b@example.invalid","B","unused","USER");
        db.update("insert into sp_account(ref,owner_id,label,balance) values(?,?,?,?)",
            "held-sender","held-a","A",new BigDecimal("100000"));
        db.update("insert into sp_account(ref,owner_id,label,balance) values(?,?,?,?)",
            "held-recipient","held-b","B",BigDecimal.ZERO);
        db.update("insert into sp_contact(owner_id,ref,label) values(?,?,?)",
            "held-a","held-recipient","B");
        // This amount would be rejected by the rules-only policy.
        var payment=new Ledger.Payment("held-sender","held-recipient",new BigDecimal("50000.00"));
        var first=ledger.submit("held-a","held-key-001",payment);
        assertEquals("ON_HOLD",first.get("status"));
        var replay=ledger.submit("held-a","held-key-001",payment);
        assertEquals(first.get("id"),replay.get("id"));
        assertEquals(0,new BigDecimal("100000").compareTo(db.queryForObject(
            "select balance from sp_account where ref='held-sender'",BigDecimal.class)));
        assertEquals(0,BigDecimal.ZERO.compareTo(db.queryForObject(
            "select balance from sp_account where ref='held-recipient'",BigDecimal.class)));
        assertEquals(1,db.queryForObject("select count(*) from sp_transfer where owner_id='held-a'",Integer.class));
    }
}
