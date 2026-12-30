package com.securepay.wallet;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;
import java.net.InetSocketAddress;
import java.math.BigDecimal;
import tools.jackson.databind.ObjectMapper;
import static org.junit.jupiter.api.Assertions.*;
import static com.securepay.wallet.Assessment.*;

class AssessmentTest {
    private final Features features = new Features(BigDecimal.ONE,0,null,0,0,0,BigDecimal.ZERO,
        0,BigDecimal.ZERO,0,BigDecimal.ZERO,null,0);
    private Evidence remote(String payload,int delay,Mode mode) throws Exception {
        var server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        server.createContext("/v1/assess",exchange->{
            try(exchange){
                exchange.getRequestBody().readAllBytes();
                if(delay>0) Thread.sleep(delay);
                byte[] bytes=payload.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200,bytes.length);
                exchange.getResponseBody().write(bytes);
            }catch(InterruptedException ex){Thread.currentThread().interrupt();}
        });
        server.start();
        try{
            return new Assessment(null,new ObjectMapper(),mode,"http://127.0.0.1:"+server.getAddress().getPort(),
                delay>0?100:2000).predict(features);
        }finally{server.stop(0);}
    }
    @Test void timeoutHoldsOnlyWhenRequired() throws Exception {
        var required=remote("{}",450,Mode.REQUIRED);
        assertEquals("UNAVAILABLE",required.status());
        assertTrue(required.needsHold());
        assertFalse(remote("{}",450,Mode.SHADOW).needsHold());
    }
    @Test void invalidScoresAndCorruptResponsesHold() throws Exception {
        var invalid=remote("""
            {"riskIndex":105,"reasons":["signal"],"recommendedAction":"APPROVED","modelVersion":"mock-v1"}
            """,0,Mode.REQUIRED);
        assertTrue(invalid.needsHold());
        assertEquals("INVALID",invalid.status());
        assertTrue(remote("invalid-json",0,Mode.REQUIRED).needsHold());
    }
    @Test void stalePredictionCannotApprove() throws Exception {
        var result=remote("""
            {"riskIndex":10,"fraudProbabilityPct":10,"reasons":["signal"],"recommendedAction":"APPROVED",
             "modelVersion":"securepay-behaviour-v2-test","featureVersion":"wallet-v2","historyCount":0,
             "riskLevel":"LOW","observations":[]}
            """,0,Mode.REQUIRED);
        assertFalse(result.needsHold());
        assertTrue(result.stale().needsHold());
        assertNull(result.stale().prediction());
    }
    @Test void mockCannotDriveRequiredMode(){
        String mock="""
            {"riskIndex":10,"reasons":["test signal"],"recommendedAction":"APPROVED","modelVersion":"mock-v1"}
            """;
        assertEquals("INVALID",org.junit.jupiter.api.Assertions.assertDoesNotThrow(()->remote(mock,0,Mode.REQUIRED)).status());
    }
    @Test void versionedModelRequiresBoundedProbabilityAndMatchingHistory() throws Exception {
        var valid=remote("""
            {"modelVersion":"securepay-behaviour-v2-fixture","featureVersion":"wallet-v2",
             "historyCount":0,"riskIndex":42,"fraudProbabilityPct":42.5,"riskLevel":"MEDIUM",
             "recommendedAction":"VERIFY","reasons":["Amount signal"],"observations":[]}
            """,0,Mode.SHADOW);
        assertEquals("OK",valid.status());
        var invalid=remote("""
            {"modelVersion":"securepay-behaviour-v2-fixture","featureVersion":"wallet-v2",
             "historyCount":0,"riskIndex":42,"fraudProbabilityPct":101,
             "recommendedAction":"APPROVED","reasons":["Amount signal"],"riskLevel":"LOW","observations":[]}
            """,0,Mode.REQUIRED);
        assertEquals("INVALID",invalid.status());
        assertTrue(invalid.needsHold());
    }
}
