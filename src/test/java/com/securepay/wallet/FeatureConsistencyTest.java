package com.securepay.wallet;

import java.math.BigDecimal;
import java.time.*;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import tools.jackson.databind.ObjectMapper;
import static org.junit.jupiter.api.Assertions.*;

class FeatureConsistencyTest {
    @Test void strictlyPriorSettledHistoryMatchesPythonFixture(){
        var db=new JdbcTemplate(new DriverManagerDataSource("jdbc:h2:mem:feature_fixture;DB_CLOSE_DELAY=-1","sa",""));
        db.execute("create table sp_transfer(owner_id varchar, recipient varchar, amount decimal(20,2), status varchar, settled_at timestamp with time zone)");
        var now=OffsetDateTime.parse("2025-01-06T12:00:00Z");
        for(int i=1;i<=3;i++)
            db.update("insert into sp_transfer values(?,?,?,?,?)","a",i==3?"y":"x",
                BigDecimal.valueOf(i*100),"COMPLETED",now.minusMinutes(4-i));
        db.update("insert into sp_transfer values(?,?,?,?,?)","a","x",BigDecimal.valueOf(999),"COMPLETED",now);
        db.update("insert into sp_transfer values(?,?,?,?,?)","a","x",BigDecimal.valueOf(999),"ON_HOLD",now.minusSeconds(1));
        var service=new Assessment(db,new ObjectMapper(),Assessment.Mode.RULES,"http://localhost",1000);
        var f=service.features("a","x",BigDecimal.valueOf(1000),now);
        assertEquals(3,f.historyCount());
        assertEquals(2,f.priorRecipient());
        assertEquals(3,f.recent10m());
        assertEquals(3,f.count1h());
        assertEquals(200,f.meanAmount().doubleValue(),1e-9);
        assertEquals(200,f.medianAmount(),1e-9);
        assertEquals(Math.sqrt(20000.0/3),f.stdAmount(),1e-9);
        assertEquals(100,f.madAmount(),1e-9);
        assertEquals(0,f.hourShare(),1e-9);
        assertEquals(now.toEpochSecond(),f.timestamp().longValue());
    }
}
