package com.securepay.wallet;

import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.math.BigDecimal;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import tools.jackson.databind.ObjectMapper;

@Service
class Assessment {
    enum Mode { RULES, SHADOW, REQUIRED }
    record Features(BigDecimal amount, long historyCount, BigDecimal meanAmount, long priorRecipient,
                    long recent10m, long count24h, BigDecimal total24h, long count7d, BigDecimal total7d,
                    long count30d, BigDecimal total30d, Long gapSeconds, long distinctRecipients) {}
    record Prediction(String modelVersion, Integer riskIndex, List<String> reasons,
                      String recommendedAction, BigDecimal fraudProbabilityPct) {}
    record Evidence(String featureVersion, Mode mode, String status, Features features, Prediction prediction, long latencyMs) {
        boolean needsHold(){
            return mode==Mode.REQUIRED && (prediction==null || !prediction.recommendedAction().equals("APPROVED"));
        }
        Evidence stale(){return new Evidence(featureVersion,mode,"STALE",features,null,latencyMs);}
    }
    record Scan(String text,String image,String expectedRecipient,String expectedAmount) {}
    record Finding(String kind,String subject,List<String> warnings) {}
    private final JdbcTemplate db;
    private final ObjectMapper json;
    private final Mode mode;
    private final String base;
    private final Duration timeout;
    private final HttpClient http;

    Assessment(JdbcTemplate db,ObjectMapper json,@Value("${RISK_MODE:RULES}") Mode mode,
               @Value("${RISK_URL:http://127.0.0.1:8000}") String base,
               @Value("${RISK_TIMEOUT_MS:1500}") int millis){
        this.db=db;
        this.json=json;
        this.mode=mode;
        this.base=base;
        timeout=Duration.ofMillis(millis);
        http=HttpClient.newBuilder().connectTimeout(timeout).build();
    }
    Features features(String owner,String recipient,BigDecimal amount,OffsetDateTime now){
        return db.queryForObject("""
            select count(*), avg(amount), count(case when recipient=? then 1 end),
              count(case when settled_at>=? then 1 end),
              count(case when settled_at>=? then 1 end),sum(case when settled_at>=? then amount else 0 end),
              count(case when settled_at>=? then 1 end),sum(case when settled_at>=? then amount else 0 end),
              count(case when settled_at>=? then 1 end),sum(case when settled_at>=? then amount else 0 end),
              max(settled_at),count(distinct recipient)
            from sp_transfer where owner_id=? and status='COMPLETED' and settled_at < ?
            """,(rs,n)->{
                var last=rs.getObject(11,OffsetDateTime.class);
                return new Features(amount,rs.getLong(1),rs.getBigDecimal(2),rs.getLong(3),rs.getLong(4),
                    rs.getLong(5),rs.getBigDecimal(6)==null?BigDecimal.ZERO:rs.getBigDecimal(6),
                    rs.getLong(7),rs.getBigDecimal(8)==null?BigDecimal.ZERO:rs.getBigDecimal(8),
                    rs.getLong(9),rs.getBigDecimal(10)==null?BigDecimal.ZERO:rs.getBigDecimal(10),
                    last==null?null:Duration.between(last,now).toSeconds(),rs.getLong(12));
            },recipient,now.minusMinutes(10),now.minusDays(1),now.minusDays(1),now.minusDays(7),now.minusDays(7),
              now.minusDays(30),now.minusDays(30),owner,now);
    }
    String encode(Evidence e){return json.writeValueAsString(e);}
    private <T> T post(String path,Object body,Class<T> type) throws Exception {
        var request=HttpRequest.newBuilder(URI.create(base+path)).timeout(timeout)
            .header("Content-Type","application/json").POST(HttpRequest.BodyPublishers.ofByteArray(json.writeValueAsBytes(body))).build();
        var res=http.sendAsync(request,HttpResponse.BodyHandlers.ofByteArray()).orTimeout(timeout.toMillis(),
            java.util.concurrent.TimeUnit.MILLISECONDS).get();
        if(res.statusCode()==400 || res.statusCode()==422)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Use one readable QR or a supported URL.");
        if(res.statusCode()!=200 || res.body().length>16384) throw new IllegalStateException();
        return json.readValue(res.body(),type);
    }
    Finding scan(Scan s){
        if((s.image()!=null && s.image().length()>1400000) || (s.text()!=null && s.text().length()>2048))
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE,"Input too large.");
        try{return post("/v1/scan",s,Finding.class);}
        catch(ResponseStatusException ex){throw ex;}
        catch(Exception ex){
            if(ex instanceof InterruptedException)Thread.currentThread().interrupt();
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Scanner unavailable. No check performed.");
        }
    }
    Evidence predict(Features f){
        long start=System.nanoTime();
        if(mode==Mode.RULES)return new Evidence("wallet-v1",mode,"DISABLED",f,null,0);
        Prediction p=null;
        String status="UNAVAILABLE";
        try{
            var result=post("/v1/assess",f,Prediction.class);
            if(result!=null && "mock-v1".equals(result.modelVersion()) && result.fraudProbabilityPct()==null &&
                result.riskIndex()!=null && result.riskIndex()>=0 && result.riskIndex()<=100 &&
                Set.of("APPROVED","VERIFY","ON_HOLD","REJECTED").contains(result.recommendedAction()) &&
                result.reasons()!=null && !result.reasons().isEmpty() && result.reasons().size()<=8 &&
                result.reasons().stream().allMatch(r->r!=null && !r.isBlank() && r.length()<=256)){
                p=result;
                status="OK";
            }else status="INVALID";
        }catch(Exception ex){
            if(ex instanceof InterruptedException) Thread.currentThread().interrupt();
        }
        return new Evidence("wallet-v1",mode,status,f,p,(System.nanoTime()-start)/1_000_000);
    }
}
