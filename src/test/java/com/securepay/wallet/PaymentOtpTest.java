package com.securepay.wallet;

import org.junit.jupiter.api.*;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.server.ResponseStatusException;


import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@org.springframework.test.context.TestExecutionListeners(
    org.springframework.test.context.support.DependencyInjectionTestExecutionListener.class)
@ActiveProfiles("test")
@Import(PaymentOtpTest.MailConfig.class)
class PaymentOtpTest {
    @TestConfiguration
    static class MailConfig {
        static final java.util.concurrent.atomic.AtomicReference<SimpleMailMessage> last=new java.util.concurrent.atomic.AtomicReference<>();
        @Bean @Primary JavaMailSender testMail(){
            return (JavaMailSender)java.lang.reflect.Proxy.newProxyInstance(JavaMailSender.class.getClassLoader(),
                new Class<?>[]{JavaMailSender.class},(proxy,method,args)->{
                    if(method.getName().equals("hashCode")) return System.identityHashCode(proxy);
                    if(method.getName().equals("equals")) return proxy==args[0];
                    if(method.getName().equals("toString")) return "Test mail sender";
                    if(method.getName().equals("send") && args[0] instanceof SimpleMailMessage message){last.set(message);return null;}
                    throw new UnsupportedOperationException(method.getName());
                });
        }
    }
    @Autowired JdbcTemplate db;
    @Autowired PaymentOtp otp;
    @Autowired Ledger ledger;
    @Autowired JavaMailSender mail;
    @BeforeEach void setup(){
        db.update("insert into sp_user(id,email,display_name,password_hash,user_role) values('otp-a','a@example.invalid','A','hash','USER')");
        db.update("insert into sp_user(id,email,display_name,password_hash,user_role) values('otp-b','b@example.invalid','B','hash','USER')");
        db.update("insert into sp_account(ref,owner_id,label,balance) values('SP0000000000000001','otp-a','A',1000),('SP0000000000000002','otp-b','B',0)");
        db.update("insert into sp_contact(owner_id,ref,label) values('otp-a','SP0000000000000002','B')");
        db.update("""
          insert into sp_transfer(id,owner_id,request_key,sender,recipient,amount,status,score,reasons,policy,decision)
          values('otp-t','otp-a','otp-key-1','SP0000000000000001','SP0000000000000002',100,'VERIFY',65,'OTP','test','OTP')
          """);
    }
    @AfterEach void clean(){
        db.update("delete from sp_notice where transfer_id='otp-t'");
        db.update("delete from sp_audit where transfer_id='otp-t'");
        db.update("delete from sp_payment_otp where transfer_id='otp-t'");
        db.update("delete from sp_transfer where id='otp-t'");
        db.update("delete from sp_contact where owner_id='otp-a'");
        db.update("delete from sp_account where owner_id in ('otp-a','otp-b')");
        db.update("delete from sp_user where id in ('otp-a','otp-b')");
        MailConfig.last.set(null);
    }
    @Test void verifiesOnceAndBlocksBypass(){
        assertThrows(ResponseStatusException.class,()->ledger.resolve("otp-a","otp-t",false,"APPROVE","Bypass"));
        otp.send("otp-a","otp-t");
        var message=MailConfig.last.get();
        assertNotNull(message);
        assertEquals("a@example.invalid",message.getTo()[0]);
        assertTrue(message.getText().contains("Amount: INR 100.00"));
        assertTrue(message.getText().contains("Recipient: B"));
        assertTrue(message.getText().contains("Recipient reference: SP0000000000000002"));
        assertTrue(message.getText().contains("From account: SP0000000000000001"));
        assertTrue(message.getText().contains("Transaction ID: otp-t"));
        assertTrue(message.getText().contains("Requested at (UTC):"));
        var matcher=java.util.regex.Pattern.compile("code is ([0-9]{6})").matcher(message.getText());
        assertTrue(matcher.find());
        String code=matcher.group(1);
        String wrong=code.equals("000000")?"111111":"000000";
        assertThrows(ResponseStatusException.class,()->otp.verify("otp-b","otp-t",code));
        assertThrows(ResponseStatusException.class,()->otp.verify("otp-a","otp-t",wrong));
        assertEquals(1,db.queryForObject("select attempts from sp_payment_otp where transfer_id='otp-t'",Integer.class));
        otp.verify("otp-a","otp-t",code);
        assertEquals("COMPLETED",db.queryForObject("select status from sp_transfer where id='otp-t'",String.class));
        assertEquals(900,db.queryForObject("select balance from sp_account where ref='SP0000000000000001'",Integer.class));
        assertThrows(ResponseStatusException.class,()->otp.verify("otp-a","otp-t",code));
    }
    @Test void expiredCodeCannotMoveFunds(){
        otp.send("otp-a","otp-t");
        var message=MailConfig.last.get();
        assertNotNull(message);
        var matcher=java.util.regex.Pattern.compile("code is ([0-9]{6})").matcher(message.getText());
        assertTrue(matcher.find());
        db.update("update sp_payment_otp set expires_at=current_timestamp - interval '1' minute where transfer_id='otp-t'");
        assertThrows(ResponseStatusException.class,()->otp.verify("otp-a","otp-t",matcher.group(1)));
        assertEquals("VERIFY",db.queryForObject("select status from sp_transfer where id='otp-t'",String.class));
    }
}
