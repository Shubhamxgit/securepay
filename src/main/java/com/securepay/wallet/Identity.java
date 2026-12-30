package com.securepay.wallet;

import java.util.*;
import java.time.Instant;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.*;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import static org.springframework.http.HttpStatus.*;

@RestController
@RequestMapping("/api")
public class Identity {
    private final JdbcTemplate db;
    private final BCryptPasswordEncoder hash;
    private final JwtEncoder encoder;
    private final String dummy;
    @Value("${RISK_MODE:RULES}") private Assessment.Mode riskMode;
    @Value("${securepay.demo.inbox.url:}") private String demoInboxUrl;
    Identity(JdbcTemplate db, BCryptPasswordEncoder hash, JwtEncoder encoder) {
        this.db=db; this.hash=hash; this.encoder=encoder;
        dummy=hash.encode(UUID.randomUUID().toString());
    }
    record Credentials(@NotBlank @Email @Size(max=254) String email,
                       @NotBlank @Size(min=10,max=72) String password, String name) {}
    static String label(String name) {
        if(name==null || name.isBlank() || name.length()>80 || name.chars().anyMatch(Character::isISOControl))
            throw new IllegalArgumentException("Enter a name of 1 to 80 characters.");
        return name.strip();
    }
    static String id(){return UUID.randomUUID().toString();}
    static String account(JdbcTemplate db,String owner,String name,BigDecimal amount){
        String ref="SP"+id().replace("-","").substring(0,16).toUpperCase(Locale.ROOT);
        db.update("insert into sp_account(ref,owner_id,label,balance) values(?,?,?,?)",ref,owner,label(name),amount);
        return ref;
    }
    private void validate(String password){
        if(password.getBytes(StandardCharsets.UTF_8).length>72)
            throw new IllegalArgumentException("Use a password of at most 72 UTF-8 bytes.");
    }
    String create(String name,String email,String password,String role){
        validate(password);
        String uid=id();
        db.update("insert into sp_user(id,email,display_name,password_hash,user_role) values(?,?,?,?,?)",
            uid,email.toLowerCase(Locale.ROOT),label(name),hash.encode(password),role);
        return uid;
    }
    @Bean ApplicationRunner fixtures(@Value("${SECUREPAY_DEMO_PASSWORD:}") String password,
                                     @Value("${securepay.classroom:false}") boolean classroom,
                                     org.springframework.transaction.support.TransactionTemplate transaction){
        return args -> {
            if(password.isBlank()) return;
            if(password.length()<12) throw new IllegalStateException("Use a longer demo password");
            transaction.executeWithoutResult(status -> {
                if(db.queryForObject("select count(*) from sp_user where email='ananya@securepay.invalid'",Integer.class)>0) return;
                String customer=create("Ananya Sharma","ananya@securepay.invalid",password,"USER");
                String recipient=create("Rohan Mehta","rohan@securepay.invalid",classroom ? password : id(),"USER");
                String from=account(db,customer,"Savings",new BigDecimal("100000.00"));
                account(db,customer,"Everyday",new BigDecimal("12400.00"));
                String to=account(db,recipient,"Savings",BigDecimal.ZERO);
                db.update("insert into sp_contact(owner_id,ref,label) values(?,?,?)",customer,to,"Rohan Mehta");
                if (classroom) {
                    db.update("insert into sp_contact(owner_id,ref,label) values(?,?,?)",recipient,from,"Ananya Sharma");
                    Map<String,DemoWallet> wallets=new HashMap<>();
                    wallets.put("ananya",new DemoWallet(customer,from));
                    wallets.put("rohan",new DemoWallet(recipient,to));
                    demoRows("wallet-recipients.csv").forEach(fields->{
                        String name=fields[1];
                        String owner=create(name,fields[0]+"@securepay.invalid",password,"USER");
                        String ref=account(db,owner,"Savings",new BigDecimal(fields[2]));
                        wallets.put(fields[0],new DemoWallet(owner,ref));
                        db.update("insert into sp_contact(owner_id,ref,label) values(?,?,?)",customer,ref,name);
                        db.update("insert into sp_contact(owner_id,ref,label) values(?,?,?)",owner,from,"Ananya Sharma");
                    });
                    seedClassroomHistory(wallets);
                }
            });
        };
    }
    private record DemoWallet(String owner,String ref){}
    private static java.util.stream.Stream<String[]> demoRows(String file){
        try {
            return new org.springframework.core.io.ClassPathResource("demo/"+file)
                .getContentAsString(StandardCharsets.UTF_8).lines().skip(1)
                .filter(row->!row.isBlank()).map(row->row.split(","));
        } catch (java.io.IOException e) {
            throw new IllegalStateException("Unable to load classroom seed data",e);
        }
    }
    private void seedClassroomHistory(Map<String,DemoWallet> wallets){
        var now=java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC);
        demoRows("wallet-history.csv").forEach(fields->{
            DemoWallet from=Objects.requireNonNull(wallets.get(fields[0]),"Unknown demo sender");
            DemoWallet to=Objects.requireNonNull(wallets.get(fields[1]),"Unknown demo recipient");
            classroomTransfer(from.owner(),from.ref(),to.ref(),new BigDecimal(fields[2]),
                fields[3],now.minusHours(Long.parseLong(fields[4])));
        });
    }
    private void classroomTransfer(String owner,String from,String to,BigDecimal amount,String status,
                                   java.time.OffsetDateTime timestamp){
        String transfer=id();
        db.update("""
            insert into sp_transfer(id,owner_id,request_key,sender,recipient,amount,status,score,reasons,policy,decision,created_at)
            values(?,?,?,?,?,?,?,0,?,'demo-history',?,?)
            """,transfer,owner,"classroom-"+transfer,from,to,amount,status,
            "Imported demo record. No model assessment was recorded.",status,timestamp);
        if ("COMPLETED".equals(status)) {
            db.update("update sp_transfer set settled_at=? where id=?",timestamp,transfer);
            db.update("update sp_account set balance=balance-? where ref=?",amount,from);
            db.update("update sp_account set balance=balance+? where ref=?",amount,to);
        }
        db.update("insert into sp_audit(actor,transfer_id,event_type,detail,created_at) values(?,?,?,?,?)",
            owner,transfer,status,"Sample classroom transaction",timestamp);
    }
    @Bean ApplicationRunner reviewer(@Value("${SECUREPAY_ADMIN_PASSWORD:}") String password){
        return args -> {
            if(password.isBlank()) return;
            if(password.length()<12) throw new IllegalStateException("Admin password must have at least 12 characters");
            if(db.queryForObject("select count(*) from sp_user where email='reviewer@securepay.invalid'",Integer.class)==0)
                create("Case reviewer","reviewer@securepay.invalid",password,"ADMIN");
        };
    }
    @GetMapping("/health") Map<String,Object> health(){
        return Map.of("status","UP","database",db.queryForObject("select count(*) from sp_user where 1=0",Integer.class)==0);
    }
    @PostMapping("/auth/register") @Transactional @ResponseStatus(CREATED)
    public Map<String,String> register(@Valid @RequestBody Credentials c){
        if(c.email().toLowerCase(Locale.ROOT).endsWith("@securepay.invalid"))
            throw new ResponseStatusException(CONFLICT,"Use a fictional email such as your-name@example.test. The securepay.invalid domain is reserved for demo accounts.");
        String uid=create(c.name(),c.email(),c.password(),"USER");
        return Map.of("reference",account(db,uid,"Savings",new BigDecimal("100000.00")));
    }
    @PostMapping("/auth/login")
    Map<String,String> login(@Valid @RequestBody Credentials c){
        validate(c.password());
        var rows=db.queryForList("select id,password_hash from sp_user where email=?",c.email().toLowerCase(Locale.ROOT));
        String computed=rows.isEmpty()?dummy:(String)rows.getFirst().get("password_hash");
        if(!hash.matches(c.password(),computed) || rows.isEmpty()) throw new ResponseStatusException(UNAUTHORIZED,"Invalid login.");
        Instant now=Instant.now();
        var claims=JwtClaimsSet.builder().issuer("securepay").subject((String)rows.getFirst().get("id"))
            .issuedAt(now).expiresAt(now.plusSeconds(1800)).id(id()).build();
        return Map.of("token",encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(),claims)).getTokenValue());
    }
    @GetMapping("/users/me")
    Map<String,Object> me(Authentication user){
        var profile=db.queryForMap("select display_name as \"name\",email as \"email\",user_role as \"role\" from sp_user where id=?",user.getName());
        profile.put("riskMode",riskMode.name());
        profile.put("demoInboxUrl",demoInboxUrl);
        profile.put("paymentBands",Map.of("warnFrom",PaymentBands.WARN_FROM,"otpFrom",PaymentBands.OTP_FROM,"otpThrough",PaymentBands.OTP_THROUGH));
        return profile;
    }
}

@RestControllerAdvice
class SafeErrors {
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<?> status(ResponseStatusException e){
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("message",Objects.requireNonNullElse(e.getReason(),"Request unavailable.")));
    }
    @ExceptionHandler(DataIntegrityViolationException.class)
    @ResponseStatus(CONFLICT) Map<String,String> conflict(DataIntegrityViolationException e){
        if (e.getMostSpecificCause() instanceof java.sql.SQLException sql)
            org.slf4j.LoggerFactory.getLogger(SafeErrors.class).warn("Wallet data constraint rejected a write (SQL state {}, code {})",sql.getSQLState(),sql.getErrorCode());
        return Map.of("message","Record already exists or conflicts with stored data.");
    }
    @ExceptionHandler({IllegalArgumentException.class,MethodArgumentNotValidException.class,HttpMessageNotReadableException.class,
        org.springframework.web.bind.MissingRequestHeaderException.class})
    @ResponseStatus(BAD_REQUEST) Map<String,String> invalid(Exception e){
        return Map.of("message",e instanceof IllegalArgumentException ? "Check names, amount and references." : "Check the required fields and request format.");
    }
}
