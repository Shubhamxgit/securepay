package com.securepay.wallet;

import java.math.BigDecimal;
import java.time.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ActiveProfiles("test")
@SpringBootTest(properties={"spring.datasource.url=jdbc:h2:mem:context_policy_test;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
    "spring.datasource.driver-class-name=org.h2.Driver","spring.datasource.username=sa","spring.datasource.password="})
class ContextPaymentTest {
    @Autowired JdbcTemplate db;
    @Autowired Ledger ledger;
    @MockitoSpyBean Assessment assessment;
    record Wallet(String owner,String from,String rent,String other) {}
    private String id(){return UUID.randomUUID().toString();}
    private Wallet wallet(){
        String owner=id(), recipient=id(), otherOwner=id();
        for(String user:List.of(owner,recipient,otherOwner))
            db.update("insert into sp_user(id,email,display_name,password_hash,user_role) values(?,?,?,?,?)",
                user,user+"@example.invalid","Test","unused","USER");
        String from=id().substring(0,24),rent=id().substring(0,24),other=id().substring(0,24);
        db.update("insert into sp_account(ref,owner_id,label,balance) values(?,?,?,?)",from,owner,"Sender",100000);
        db.update("insert into sp_account(ref,owner_id,label,balance) values(?,?,?,?)",rent,recipient,"Rent",0);
        db.update("insert into sp_account(ref,owner_id,label,balance) values(?,?,?,?)",other,otherOwner,"Other",0);
        for(String ref:List.of(rent,other))
            db.update("insert into sp_contact(owner_id,ref,label) values(?,?,?)",owner,ref,"Contact");
        return new Wallet(owner,from,rent,other);
    }
    private void past(Wallet w,String recipient,int amount,OffsetDateTime time){
        String tx=id();
        db.update("""
            insert into sp_transfer(id,owner_id,request_key,sender,recipient,amount,status,score,reasons,policy,decision,created_at,settled_at)
            values(?,?,?,?,?,?,'COMPLETED',0,'Fixture','demo-history','APPROVED',?,?)
            """,tx,w.owner(),tx,w.from(),recipient,amount,time,time);
    }
    private Map<String,Object> pay(Wallet w,String recipient,int amount){
        return ledger.submit(w.owner(),id(),new Ledger.Payment(w.from(),recipient,BigDecimal.valueOf(amount)));
    }
    @Test void decisionsUseHistoryAlongsideModelScore(){
        var score=new AtomicReference<>(99);
        doAnswer(call->{
            Assessment.Features f=call.getArgument(0); int value=score.get();
            var p=new Assessment.Prediction("securepay-behaviour-v2-test",value,List.of("Fixture"),"REJECT",
                BigDecimal.valueOf(value),"wallet-v2","HIGH",f.historyCount(),List.of());
            return new Assessment.Evidence("wallet-v2",Assessment.Mode.REQUIRED,"OK",f,p,1);
        }).when(assessment).predict(any());
        var fresh=wallet();
        var first=pay(fresh,fresh.rent(),7000);
        assertEquals("OTP",first.get("decision")); assertEquals("VERIFY",first.get("status"));
        var now=OffsetDateTime.now(ZoneOffset.UTC);
        var rent=wallet();
        past(rent,rent.other(),500,now.minusDays(1));
        past(rent,rent.rent(),7000,now.minusDays(30));
        var monthly=pay(rent,rent.rent(),7000);
        assertEquals("WARN",monthly.get("decision"));
        assertTrue(monthly.get("reasons").toString().contains("Monthly payment"));
        var daily=wallet();
        for(int i=1;i<=3;i++)past(daily,daily.rent(),500,now.minusDays(i));
        score.set(72);
        var normal=pay(daily,daily.rent(),500);
        assertEquals("APPROVE",normal.get("decision")); assertEquals("COMPLETED",normal.get("status"));
        var rapid=wallet();
        for(int i=1;i<=3;i++)past(rapid,rapid.other(),100,now.minusMinutes(i));
        score.set(99);
        var suspicious=pay(rapid,rapid.rent(),1000);
        assertEquals("REJECT",suspicious.get("decision")); assertEquals("REJECTED",suspicious.get("status"));
        assertEquals(0,new BigDecimal("100000").compareTo(db.queryForObject(
            "select balance from sp_account where ref=?",BigDecimal.class,rapid.from())));
    }
}
