package com.securepay.wallet;

import java.util.*;
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.transaction.annotation.Transactional;
import jakarta.validation.Valid;
import static org.springframework.http.HttpStatus.*;
import static com.securepay.wallet.Ledger.*;

@RestController
@RequestMapping("/api")
class WalletApi {
    private final JdbcTemplate db;
    private final Ledger ledger;
    private final Assessment service;
    private final PaymentOtp otp;
    private final Identity identity;
    WalletApi(JdbcTemplate db,Ledger ledger,Assessment service,PaymentOtp otp,Identity identity){this.otp=otp;this.service=service;this.db=db;this.ledger=ledger;this.identity=identity;}
    record Entry(String name,String reference){}
    record Review(String action,String reason){}
    private String actor(Authentication auth,boolean admin){
        String uid=auth.getName();
        var roles=db.queryForList("select user_role from sp_user where id=?",String.class,uid);
        if(roles.isEmpty()) throw new ResponseStatusException(UNAUTHORIZED);
        if(!roles.getFirst().equals(admin?"ADMIN":"USER")){
            ledger.audit(uid,null,"ACCESS_DENIED",admin?"Reviewer permission required":"Customer permission required");
            throw new ResponseStatusException(FORBIDDEN,"Access denied.");
        }
        return uid;
    }
    @GetMapping("/behavior")
    Assessment.Features profile(Authentication auth){
        return service.features(actor(auth,false),"",null,java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC));
    }
    @PostMapping("/scan")
    Assessment.Finding scan(Authentication auth,@RequestBody Assessment.Scan input){
        actor(auth,false);
        return service.scan(input);
    }
    @GetMapping("/accounts")
    List<?> accounts(Authentication auth){
        return db.queryForList("""
            select ref as "reference",label as "name",balance as "balance",active as "active"
            from sp_account where owner_id=? order by balance desc,ref
            """,actor(auth,false));
    }
    @PostMapping("/accounts")
    Map<?,?> create(Authentication auth,@RequestBody Entry e){
        return Map.of("reference",Identity.account(db,actor(auth,false),e.name(),BigDecimal.ZERO));
    }
    @GetMapping("/beneficiaries")
    List<?> contacts(Authentication auth){
        return db.queryForList("""
            select ref as "reference",label as "name",active as "active" from sp_contact where owner_id=? order by label
            """,actor(auth,false));
    }
    @PostMapping("/beneficiaries")
    Map<?,?> add(Authentication auth,@RequestBody Entry e){
        String uid=actor(auth,false);
        if(e.reference()==null || !e.reference().matches("SP[A-F0-9]{16}")) throw new ResponseStatusException(BAD_REQUEST,"Use a simulated SecurePay account reference.");
        if(db.update("""
            insert into sp_contact(owner_id,ref,label)
            select ?,ref,? from sp_account where ref=? and owner_id<>? and active=true
            """,uid,Identity.label(e.name()),e.reference(),uid)!=1) throw new ResponseStatusException(BAD_REQUEST,"Use another user's active demo account.");
        return Map.of("reference",e.reference());
    }
    @PostMapping("/payments")
    Map<?,?> pay(Authentication auth,@RequestHeader("Idempotency-Key") String key,@RequestBody Payment p){
        String owner=actor(auth,false);
        var result=ledger.submit(owner,key,p);
        if("OTP".equals(result.get("decision")) && "VERIFY".equals(result.get("status"))){
            try {otp.send(owner,(String)result.get("id"));result.put("emailStatus","SENT");}
            catch(ResponseStatusException ex){result.put("emailStatus",ex.getStatusCode().value()==429?"RETRY_AVAILABLE":"DELIVERY_FAILED");}
        }
        return result;
    }
    record Code(String code){}
    @PostMapping("/payments/{id}/otp")
    Map<?,?> resend(Authentication auth,@PathVariable String id){
        otp.send(actor(auth,false),id);
        return Map.of("emailStatus","SENT");
    }
    @PostMapping("/payments/{id}/otp/verify")
    Map<?,?> verifyCode(Authentication auth,@PathVariable String id,@RequestBody Code code){
        otp.verify(actor(auth,false),id,code.code());
        return ledger.view(id);
    }
    @PostMapping("/payments/{id}/verify")
    Map<?,?> verify(Authentication auth,@PathVariable String id,@RequestBody Review r){
        return ledger.resolve(actor(auth,false),id,false,r.action(),"Simulated user decision");
    }
    // A recipient can see an incoming receipt, but not the sender's behavioural evidence.
    private static final String PARTICIPANT_VIEW="""
        select t.id as "id",sender as "accountReference",recipient as "beneficiaryReference",
        amount as "amount",status as "status",t.created_at as "createdAt",
        case when owner_id=? then assessment end as "assessment",
        case when owner_id=? then score end as "score",
        case when owner_id=? then reasons end as "reasons",
        case when owner_id=? then policy end as "policy",
        case when owner_id=? then decision end as "decision"
        from sp_transfer t
        """;
    private static final String OWN=" where (t.owner_id=? or (t.status='COMPLETED' and recipient in (select ref from sp_account where owner_id=?)))";
    @GetMapping("/transactions")
    List<?> history(Authentication auth){
        String uid=actor(auth,false);
        return db.queryForList(PARTICIPANT_VIEW+OWN+" order by t.created_at desc",uid,uid,uid,uid,uid,uid,uid);
    }
    @GetMapping("/transactions/{id}")
    Map<?,?> receipt(Authentication auth,@PathVariable String id){
        String uid=actor(auth,false);
        var rows=db.queryForList(PARTICIPANT_VIEW+OWN+" and t.id=?",uid,uid,uid,uid,uid,uid,uid,id);
        if(rows.isEmpty()) throw missing();
        return rows.getFirst();
    }
    @GetMapping("/notifications")
    List<?> notices(Authentication auth){
        return db.queryForList("""
            select message as "message",transfer_id as "transactionId",created_at as "createdAt"
            from sp_notice where delivered_at is not null and owner_id=? order by id desc
            """,actor(auth,false));
    }
    @GetMapping("/admin/reviewers")
    List<?> reviewers(Authentication auth){
        actor(auth,true);
        return db.queryForList("""
            select display_name as "name",email as "email",created_at as "createdAt"
            from sp_user where user_role='ADMIN' order by display_name,email
            """);
    }
    @PostMapping("/admin/reviewers") @Transactional
    Map<String,String> addReviewer(Authentication auth,@Valid @RequestBody Identity.Credentials c){
        String actor=actor(auth,true);
        if(c.password().length()<12) throw new ResponseStatusException(BAD_REQUEST,"Reviewer passwords need at least 12 characters.");
        String id=identity.create(c.name(),c.email(),c.password(),"ADMIN");
        ledger.audit(actor,null,"REVIEWER_CREATED","Created reviewer "+id);
        return Map.of("id",id);
    }
    @GetMapping("/admin/fraud-cases")
    List<?> queue(Authentication auth){
        actor(auth,true);
        return db.queryForList(VIEW+" where t.status='ON_HOLD' order by t.created_at");
    }
    @PatchMapping("/admin/fraud-cases/{id}")
    Map<?,?> review(Authentication auth,@PathVariable String id,@RequestBody Review r){
        return ledger.resolve(actor(auth,true),id,true,r.action(),r.reason());
    }
    @GetMapping("/admin/audit")
    List<?> audit(Authentication auth){
        actor(auth,true);
        return db.queryForList("""
            select actor as "actor",transfer_id as "transactionId",event_type as "event",detail as "detail",created_at as "createdAt"
            from sp_audit order by id desc limit 100
            """);
    }
}
