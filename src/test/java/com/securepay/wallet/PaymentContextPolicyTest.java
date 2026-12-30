package com.securepay.wallet;

import java.math.BigDecimal;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.securepay.wallet.PaymentBands.Band.*;

class PaymentContextPolicyTest {
    private static final OffsetDateTime NOW=OffsetDateTime.parse("2026-12-30T12:00:00Z");
    private static BigDecimal money(int n){return BigDecimal.valueOf(n);}
    private static Assessment.Features features(int n,int median,int recent,int prior){
        return new Assessment.Features(money(500),n,money(median),prior,recent,n,money(0),n,money(0),
            n,money(0),86400L,1,"wallet-v2",NOW.toEpochSecond(),(double)median,0.,0.,0.,recent,1.);
    }
    private static PaymentContextPolicy.Event event(int amount,String recipient,int days){
        return new PaymentContextPolicy.Event(money(amount),recipient,NOW.minusDays(days));
    }
    @Test void newUserCannotBeBlockedByScoreAlone(){
        var c=PaymentContextPolicy.context(money(7000),"rent",NOW,List.of(),features(0,0,0,0));
        assertEquals(OTP,PaymentContextPolicy.decide(money(99),c).band());
    }
    @Test void regularDailySpendingAndMonthlyRentAreRecognized(){
        var events=List.of(event(500,"shop",1),event(500,"shop",2),event(500,"shop",3),event(7000,"rent",30));
        var daily=PaymentContextPolicy.context(money(500),"shop",NOW,events,features(4,500,0,3));
        assertTrue(daily.dailyPattern());
        assertEquals(APPROVE,PaymentContextPolicy.decide(money(72),daily).band());
        var rent=PaymentContextPolicy.context(money(7000),"rent",NOW,events,features(4,500,0,1));
        assertTrue(rent.monthlyRecipient());
        assertEquals(WARN,PaymentContextPolicy.decide(money(99),rent).band());
        assertFalse(PaymentContextPolicy.context(money(7000),"other",NOW,events,features(4,500,0,0)).monthlyRecipient());
        assertFalse(PaymentContextPolicy.context(money(14000),"rent",NOW,events,features(4,500,0,1)).monthlyRecipient());
    }
    @Test void corroboratedRapidAnomaliesCanStillBeBlocked(){
        var events=List.of(event(100,"old",1),event(100,"old",2),event(100,"old",3));
        var c=PaymentContextPolicy.context(money(1000),"new",NOW,events,features(3,100,3,0));
        assertEquals(REJECT,PaymentContextPolicy.decide(money(99),c).band());
        var familiar=PaymentContextPolicy.context(money(1000),"old",NOW,events,features(3,100,3,3));
        assertEquals(OTP,PaymentContextPolicy.decide(money(99),familiar).band());
    }
}
