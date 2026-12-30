package com.securepay.wallet;

import com.securepay.payment.PaymentAmounts;
import java.math.BigDecimal;
import java.util.*;
import java.time.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import static org.springframework.http.HttpStatus.*;
import static com.securepay.wallet.Identity.*;

@Service
public class Ledger {
    private final JdbcTemplate db;
    private final Assessment service;
    private final org.springframework.transaction.support.TransactionTemplate transactions;
    Ledger(JdbcTemplate db,Assessment service,org.springframework.transaction.support.TransactionTemplate transactions){
        this.db=db; this.service=service; this.transactions=transactions;
    }
    record Payment(String accountReference,String beneficiaryReference,BigDecimal amount){}
    record Risk(int score,String decision,String reasons){}
    static ResponseStatusException missing(){return new ResponseStatusException(NOT_FOUND,"Record unavailable.");}
    static ResponseStatusException conflict(String message){return new ResponseStatusException(CONFLICT,message);}
    static final String VIEW="""
        select t.id as "id", sender as "accountReference", recipient as "beneficiaryReference",
        amount as "amount", status as "status", score as "score", reasons as "reasons",
        assessment as "assessment",policy as "policy", decision as "decision", t.created_at as "createdAt"
        from sp_transfer t
        """;
    Map<String,Object> view(String id){return db.queryForMap(VIEW+" where t.id=?",id);}
    private void lockUser(String owner){
        db.queryForObject("select id from sp_user where id=? for update",String.class,owner);
    }
    private Risk assess(Assessment.Features f){
        var amount=f.amount();
        var reasons=new ArrayList<String>();
        int score=0;
        if(amount.compareTo(BigDecimal.valueOf(50000))>=0){score=95;reasons.add("Amount at least ₹50,000");}
        else if(amount.compareTo(BigDecimal.valueOf(20000))>=0){score=65;reasons.add("Amount at least ₹20,000");}
        else if(amount.compareTo(BigDecimal.valueOf(5000))>=0){score=35;reasons.add("Amount at least ₹5,000");}
        if(f.priorRecipient()==0){score+=10;reasons.add("First payment to this recipient");}
        if(f.recent10m()>=3){score+=30;reasons.add("Three or more payments in ten minutes");}
        if(f.historyCount()>=3 &&
           amount.compareTo(f.meanAmount().multiply(BigDecimal.valueOf(3)))>0){
            score+=25;reasons.add("Over three times your average payment");
        }
        if(reasons.isEmpty()) reasons.add("No rule triggered");
        return new Risk(Math.min(score,100),score>=90?"REJECTED":score>=60?"ON_HOLD":score>=30?"VERIFY":"APPROVED",String.join(" • ",reasons));
    }
    private List<Map<String,Object>> lockAccounts(String owner,Payment p){
        var rows=db.queryForList("""
            select ref,owner_id,balance from sp_account where ref in (?,?) and active=true order by ref for update
            """,p.accountReference(),p.beneficiaryReference());
        if(rows.size()!=2 || rows.stream().noneMatch(a->owner.equals(a.get("owner_id")) && p.accountReference().equals(a.get("ref"))))
            throw missing();
        if(db.queryForList("select ref from sp_contact where owner_id=? and ref=? and active=true for update",
            owner,p.beneficiaryReference()).isEmpty()) throw missing();
        return rows;
    }
    private PaymentContextPolicy.Context paymentContext(String owner,Payment p,Assessment.Features features,OffsetDateTime now){
        var history=db.query("""
            select amount,recipient,settled_at from sp_transfer
            where owner_id=? and status='COMPLETED' and settled_at>=? and settled_at<?
            """,(rs,n)->new PaymentContextPolicy.Event(rs.getBigDecimal(1),rs.getString(2),
                rs.getObject(3,OffsetDateTime.class)),owner,now.minusDays(35),now);
        return PaymentContextPolicy.context(p.amount(),p.beneficiaryReference(),now,history,features);
    }
    void audit(String actor,String tx,String event,String detail){
        db.update("insert into sp_audit(actor,transfer_id,event_type,detail) values(?,?,?,?)",actor,tx,event,detail);
    }
    private void move(String actor,String tx,String status,String reason){
        db.update("update sp_transfer set status=? where id=?",status,tx);
        audit(actor,tx,status,reason);
    }
    private void finish(String actor,String owner,String tx,Payment p,String decision,String reason,List<Map<String,Object>> accounts){
        move(actor,tx,decision,reason);
        String status=decision;
        if(decision.equals("APPROVED")){
            if(db.update("update sp_account set balance=balance-? where ref=? and balance>=?",p.amount(),p.accountReference(),p.amount())!=1)
                throw conflict("Insufficient funds. No money moved.");
            if(db.update("update sp_account set balance=balance+? where ref=?",p.amount(),p.beneficiaryReference())!=1)
                throw missing();
            db.update("update sp_transfer set settled_at=? where id=?",OffsetDateTime.now(ZoneOffset.UTC),tx);
            status="COMPLETED";
            move(actor,tx,status,"Debit and credit posted");
            var target=accounts.stream().filter(a->p.beneficiaryReference().equals(a.get("ref"))).findFirst().orElseThrow();
            notice((String)target.get("owner_id"),tx,"Received ₹"+p.amount());
        }
        notice(owner,tx,"Payment of ₹"+p.amount()+" • "+status);
    }
    private void notice(String owner,String tx,String message){
        // Durable inbox. No external delivery inside the transaction.
        db.update("insert into sp_notice(owner_id,transfer_id,message) values(?,?,?)",owner,tx,message);
    }
    public Map<String,Object> submit(String owner,String key,Payment request){
        if(!key.matches("[A-Za-z0-9_-]{8,80}") || request.accountReference()==null || request.beneficiaryReference()==null)
            throw new ResponseStatusException(BAD_REQUEST,"Provide two references and a valid Idempotency-Key.");
        Payment p=new Payment(request.accountReference(),request.beneficiaryReference(),PaymentAmounts.normalize(request.amount()));
        var prior=replay(owner,key,p);
        if(prior!=null)return prior;
        if(db.queryForList("""
            select a.ref from sp_account a join sp_contact c on c.owner_id=a.owner_id
            where a.owner_id=? and a.ref=? and c.ref=? and a.active and c.active
            """,owner,p.accountReference(),p.beneficiaryReference()).isEmpty()) throw missing();
        var snapshot=service.features(owner,p.beneficiaryReference(),p.amount(),OffsetDateTime.now(ZoneOffset.UTC));
        // The HTTP call holds neither a database connection nor account locks.
        var assessment=service.predict(snapshot);
        return transactions.execute(status->commit(owner,key,p,assessment));
    }
    private Map<String,Object> replay(String owner,String key,Payment p){
        var existing=db.queryForList("select * from sp_transfer where owner_id=? and request_key=?",owner,key);
        if(!existing.isEmpty()){
            var row=existing.getFirst();
            if(!p.accountReference().equals(row.get("sender")) || !p.beneficiaryReference().equals(row.get("recipient")) ||
               p.amount().compareTo((BigDecimal)row.get("amount"))!=0) throw conflict("This key belongs to another request.");
            return view((String)row.get("id"));
        }
        return null;
    }
    private Map<String,Object> commit(String owner,String key,Payment p,Assessment.Evidence evidence){
        lockUser(owner);
        var prior=replay(owner,key,p);
        if(prior!=null)return prior;
        var accounts=lockAccounts(owner,p);
        var balance=accounts.stream().filter(a->p.accountReference().equals(a.get("ref"))).findFirst().orElseThrow().get("balance");
        if(p.amount().compareTo((BigDecimal)balance)>0) throw conflict("Insufficient funds. No money moved.");
        String tx=id();
        db.update("""
            insert into sp_transfer(id,owner_id,request_key,sender,recipient,amount,status,score,reasons,policy,decision)
            values(?,?,?,?,?,?,'INITIATED',0,'Pending','rules-v1','PENDING')
            """,tx,owner,key,p.accountReference(),p.beneficiaryReference(),p.amount());
        audit(owner,tx,"INITIATED","Request accepted");
        move(owner,tx,"FRAUD_CHECK","Evaluating rules-v1");
        var now=OffsetDateTime.now(ZoneOffset.UTC);
        var current=service.features(owner,p.beneficiaryReference(),p.amount(),now);
        var previous=evidence.features();
        if(current.historyCount()!=previous.historyCount() || current.recent10m()!=previous.recent10m() ||
           current.count24h()!=previous.count24h() || current.count7d()!=previous.count7d() ||
           current.count30d()!=previous.count30d() || current.count1h()!=previous.count1h() ||
           !Objects.equals(current.timestamp()/3600,previous.timestamp()/3600)) evidence=evidence.stale();
        Risk risk=evidence.mode()==Assessment.Mode.REQUIRED
            ? new Risk(0,"ON_HOLD","A usable model estimate is required. Assessment status: "+evidence.status())
            : assess(current);
        String band=null;
        var prediction=evidence.prediction();
        if(evidence.mode()==Assessment.Mode.REQUIRED && "OK".equals(evidence.status()) &&
           prediction!=null && prediction.fraudProbabilityPct()!=null){
            var decision=PaymentContextPolicy.decide(prediction.fraudProbabilityPct(),paymentContext(owner,p,current,now));
            band=decision.band().name();
            String action=switch(band){
                case "WARN", "OTP" -> "VERIFY";
                case "REJECT" -> "REJECTED";
                default -> "APPROVED";
            };
            risk=new Risk(prediction.riskIndex(),action,"Context policy: "+band+". "+decision.reason());
        }
        db.update("update sp_transfer set assessment=? where id=?",service.encode(evidence),tx);
        audit(owner,tx,"ASSESSMENT",evidence.mode()+" / "+evidence.status());
        db.update("update sp_transfer set score=?,reasons=?,policy=?,decision=? where id=?",risk.score(),risk.reasons(),
            evidence.mode()==Assessment.Mode.REQUIRED?"model-context-v2":"rules-v1",band==null?risk.decision():band,tx);
        finish(owner,owner,tx,p,risk.decision(),risk.reasons(),accounts);
        return view(tx);
    }
    @Transactional
    public Map<String,Object> resolve(String actor,String tx,boolean admin,String action,String reason){
        return resolve(actor,tx,admin,action,reason,false);
    }
    @Transactional
    public Map<String,Object> resolve(String actor,String tx,boolean admin,String action,String reason,boolean otpVerified){
        if(!"APPROVE".equals(action) && !"REJECT".equals(action)) throw new ResponseStatusException(BAD_REQUEST,"Select approve or reject.");
        String detail=label(reason);
        var owners=db.queryForList("select owner_id from sp_transfer where id=?",String.class,tx);
        if(owners.isEmpty() || (!admin && !owners.getFirst().equals(actor))) throw missing();
        String owner=owners.getFirst();
        lockUser(owner);
        var row=db.queryForMap("select * from sp_transfer where id=? for update",tx);
        if(!(admin?"ON_HOLD":"VERIFY").equals(row.get("status"))) throw conflict("This payment cannot be resolved here.");
        if(!admin && "OTP".equals(row.get("decision")) && "APPROVE".equals(action) && !otpVerified)
            throw new ResponseStatusException(FORBIDDEN,"Email verification required.");
        var p=new Payment((String)row.get("sender"),(String)row.get("recipient"),(BigDecimal)row.get("amount"));
        boolean approve="APPROVE".equals(action);
        audit(actor,tx,admin?"REVIEWED":"USER_CONFIRMATION",detail);
        finish(actor,owner,tx,p,approve?"APPROVED":"REJECTED",detail,approve?lockAccounts(owner,p):List.of());
        return view(tx);
    }
}
