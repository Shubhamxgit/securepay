package com.securepay.wallet;

import java.security.SecureRandom;
import java.time.*;
import java.util.Map;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;
import static org.springframework.http.HttpStatus.*;

@Service
class PaymentOtp {
    private final JdbcTemplate db;
    private final TransactionTemplate tx;
    private final Ledger ledger;
    private final BCryptPasswordEncoder hash;
    private final ObjectProvider<JavaMailSender> mail;
    private final String from;
    private final SecureRandom random=new SecureRandom();

    PaymentOtp(JdbcTemplate db,TransactionTemplate tx,Ledger ledger,BCryptPasswordEncoder hash,
               ObjectProvider<JavaMailSender> mail,@Value("${securepay.mail.from:securepay@localhost}") String from){
        this.db=db;this.tx=tx;this.ledger=ledger;this.hash=hash;this.mail=mail;this.from=from;
    }
    record PaymentDetails(String amount,String sender,String recipient,String recipientName,String time) {}
    record Delivery(String email,String code,String hashed,PaymentDetails payment) {}
    private static Instant instant(Object value){
        if(value instanceof java.sql.Timestamp t) return t.toInstant();
        if(value instanceof OffsetDateTime t) return t.toInstant();
        if(value instanceof Instant t) return t;
        throw new IllegalStateException("Unsupported database timestamp type");
    }
    private Map<String,Object> lock(String owner,String id){
        db.queryForList("select id from sp_user where id=? for update",owner);
        var rows=db.queryForList("select owner_id,status,decision from sp_transfer where id=? for update",id);
        if(rows.isEmpty() || !owner.equals(rows.getFirst().get("owner_id"))) throw Ledger.missing();
        var row=rows.getFirst();
        if(!"VERIFY".equals(row.get("status")) || !"OTP".equals(row.get("decision")))
            throw Ledger.conflict("This payment does not need an email code.");
        return row;
    }
    void send(String owner,String id){
        var sender=mail.getIfAvailable();
        if(sender==null) throw new ResponseStatusException(SERVICE_UNAVAILABLE,"Email is not configured.");
        Delivery d=tx.execute(st->{
            lock(owner,id);
            var now=OffsetDateTime.now(ZoneOffset.UTC);
            var rows=db.queryForList("select sent_at from sp_payment_otp where transfer_id=?",id);
            if(!rows.isEmpty() && instant(rows.getFirst().get("sent_at")).isAfter(now.minusSeconds(60).toInstant()))
                throw new ResponseStatusException(TOO_MANY_REQUESTS,"Wait 60 seconds before requesting another code.");
            String code=String.format(java.util.Locale.ROOT,"%06d",random.nextInt(1000000));
            String hashed=hash.encode(code);
            db.update("delete from sp_payment_otp where transfer_id=?",id);
            db.update("insert into sp_payment_otp(transfer_id,code_hash,expires_at,sent_at) values(?,?,?,?)",
                id,hashed,now.plusMinutes(5),now);
            String email=db.queryForObject("select email from sp_user where id=?",String.class,owner);
            var payment=db.queryForObject("""
                select t.amount,t.sender,t.recipient,c.label,t.created_at
                from sp_transfer t join sp_contact c on c.owner_id=t.owner_id and c.ref=t.recipient
                where t.id=? and t.owner_id=?
                """,(rs,n)->new PaymentDetails(rs.getBigDecimal(1).toPlainString(),rs.getString(2),rs.getString(3),
                    rs.getString(4).replaceAll("[\\p{Cntrl}]"," "),
                    rs.getObject(5,OffsetDateTime.class).withOffsetSameInstant(ZoneOffset.UTC).toString()),id,owner);
            ledger.audit(owner,id,"OTP_ISSUED","Email verification requested");
            return new Delivery(email,code,hashed,payment);
        });
        try{
            var msg=new SimpleMailMessage();
            msg.setFrom(from);msg.setTo(d.email());msg.setSubject("SecurePay payment verification");
            var p=d.payment();
            msg.setText("""
                Your SecurePay verification code is %s.
                This code expires in 5 minutes. Never share it.

                Payment details
                Amount: INR %s
                Recipient: %s
                Recipient reference: %s
                From account: %s
                Transaction ID: %s
                Requested at (UTC): %s
                Status: Awaiting email verification

                If you did not initiate this payment, do not enter or share the code.
                """.formatted(d.code(),p.amount(),p.recipientName(),p.recipient(),p.sender(),id,p.time()));
            sender.send(msg);
        }catch(RuntimeException ex){
            db.update("delete from sp_payment_otp where transfer_id=? and code_hash=?",id,d.hashed());
            throw new ResponseStatusException(SERVICE_UNAVAILABLE,"Email delivery failed. Request a new code.");
        }
    }
    void verify(String owner,String id,String code){
        if(code==null || !code.matches("[0-9]{6}")) throw new ResponseStatusException(BAD_REQUEST,"Enter a six-digit code.");
        Boolean ok=tx.execute(st->{
            lock(owner,id);
            var rows=db.queryForList("select * from sp_payment_otp where transfer_id=? for update",id);
            if(rows.isEmpty()) return false;
            var r=rows.getFirst();
            if((Boolean)r.get("used") || ((Number)r.get("attempts")).intValue()>=5 ||
                !instant(r.get("expires_at")).isAfter(Instant.now())) return false;
            if(!hash.matches(code,(String)r.get("code_hash"))){
                db.update("update sp_payment_otp set attempts=attempts+1 where transfer_id=?",id);
                return false;
            }
            db.update("update sp_payment_otp set used=true where transfer_id=?",id);
            ledger.resolve(owner,id,false,"APPROVE","Email OTP verified",true);
            return true;
        });
        if(!Boolean.TRUE.equals(ok)) throw new ResponseStatusException(BAD_REQUEST,"Invalid or expired code. Request a new code if needed.");
    }
}
