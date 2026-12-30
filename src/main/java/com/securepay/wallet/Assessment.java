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
                    long count30d, BigDecimal total30d, Long gapSeconds, long distinctRecipients,
                    String featureVersion, Long timestamp, Double medianAmount, Double stdAmount,
                    Double madAmount, Double totalAmount, long count1h, double hourShare) {
        Features(BigDecimal amount, long historyCount, BigDecimal meanAmount, long priorRecipient,
                 long recent10m, long count24h, BigDecimal total24h, long count7d, BigDecimal total7d,
                 long count30d, BigDecimal total30d, Long gapSeconds, long distinctRecipients) {
            this(amount,historyCount,meanAmount,priorRecipient,recent10m,count24h,total24h,count7d,
                total7d,count30d,total30d,gapSeconds,distinctRecipients,"wallet-v1",null,null,null,null,null,0,0);
        }
    }
    record Prediction(String modelVersion, Integer riskIndex, List<String> reasons,
                      String recommendedAction, BigDecimal fraudProbabilityPct, String featureVersion,
                      String riskLevel, Long historyCount, List<String> observations) {}
    record Evidence(String featureVersion, Mode mode, String status, Features features, Prediction prediction, long latencyMs) {
        boolean needsHold(){
            return mode==Mode.REQUIRED && (prediction==null || prediction.fraudProbabilityPct()==null);
        }
        Evidence stale(){return new Evidence(featureVersion,mode,"STALE",features,null,latencyMs);}
    }
    record Scan(String text,String image,String expectedRecipient,String expectedAmount) {}
    record PhishingAssessment(String modelVersion,Double modelScore,Boolean flagged) {}
    record Finding(String kind,String subject,List<String> warnings,PhishingAssessment phishingAssessment) {}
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
        var basic=db.queryForObject("""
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
        // The model receives aggregates only. No customer or recipient identifiers leave Java.
        record Event(double amount, OffsetDateTime time) {}
        var events=db.query("""
            select amount,settled_at from sp_transfer
            where owner_id=? and status='COMPLETED' and settled_at < ?
            """,(rs,n)->new Event(rs.getDouble(1),rs.getObject(2,OffsetDateTime.class)),owner,now);
        var amounts=events.stream().mapToDouble(Event::amount).sorted().toArray();
        Double med=median(amounts);
        double mean=basic.meanAmount()==null?0:basic.meanAmount().doubleValue();
        var deviations=Arrays.stream(amounts).map(a->Math.abs(a-(med==null?0:med))).sorted().toArray();
        double variance=Arrays.stream(amounts).map(a->(a-mean)*(a-mean)).sum();
        long hourCount=events.stream().filter(e->e.time().withOffsetSameInstant(ZoneOffset.UTC).getHour()
            ==now.withOffsetSameInstant(ZoneOffset.UTC).getHour()).count();
        long hourWindow=events.stream().filter(e->!e.time().isBefore(now.minusHours(1))).count();
        return new Features(basic.amount(),basic.historyCount(),basic.meanAmount(),basic.priorRecipient(),
            basic.recent10m(),basic.count24h(),basic.total24h(),basic.count7d(),basic.total7d(),
            basic.count30d(),basic.total30d(),basic.gapSeconds(),basic.distinctRecipients(),
            "wallet-v2",now.toEpochSecond(),med,amounts.length==0?null:Math.sqrt(variance/amounts.length),
            median(deviations),Arrays.stream(amounts).sum(),hourWindow,
            amounts.length==0?0:(double)hourCount/amounts.length);
    }
    private static Double median(double[] sorted){
        int n=sorted.length;
        return n==0?null:(sorted[(n-1)/2]+sorted[n/2])/2;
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
        try{
            var finding=post("/v1/scan",s,Finding.class);
            var phishing=finding.phishingAssessment();
            if(phishing!=null && (!"phiusiil-url-v1".equals(phishing.modelVersion()) ||
                phishing.modelScore()==null || !Double.isFinite(phishing.modelScore()) ||
                phishing.modelScore()<0 || phishing.modelScore()>1 || phishing.flagged()==null))
                throw new IllegalStateException();
            return finding;
        }
        catch(ResponseStatusException ex){throw ex;}
        catch(Exception ex){
            if(ex instanceof InterruptedException)Thread.currentThread().interrupt();
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Scanner unavailable. No check performed.");
        }
    }
    Evidence predict(Features f){
        long start=System.nanoTime();
        if(mode==Mode.RULES)return new Evidence("wallet-v2",mode,"DISABLED",f,null,0);
        Prediction p=null;
        String status="UNAVAILABLE";
        try{
            var result=post("/v1/assess",f,Prediction.class);
            boolean versionOk=result!=null && (mode==Mode.SHADOW && "mock-v1".equals(result.modelVersion()) && result.fraudProbabilityPct()==null ||
                result.modelVersion()!=null && result.modelVersion().startsWith("securepay-behaviour-v2-") &&
                "wallet-v2".equals(result.featureVersion()) && Objects.equals(result.historyCount(),f.historyCount()) &&
                result.riskLevel()!=null && Set.of("LOW","MEDIUM","HIGH","VERY_HIGH").contains(result.riskLevel()) &&
                result.observations()!=null && result.observations().size()<=8 &&
                result.observations().stream().allMatch(r->r!=null && !r.isBlank() && r.length()<=256) &&
                (result.fraudProbabilityPct()==null || result.fraudProbabilityPct().signum()>=0 &&
                 result.fraudProbabilityPct().compareTo(BigDecimal.valueOf(100))<=0));
            if(versionOk &&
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
        return new Evidence("wallet-v2",mode,status,f,p,(System.nanoTime()-start)/1_000_000);
    }
}
