package com.securepay.demo;
import com.securepay.account.*;
import com.securepay.beneficiary.*;
import com.securepay.payment.*;
import com.securepay.notification.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestExecutionListeners;
import org.springframework.test.context.support.DependencyInjectionTestExecutionListener;
import org.springframework.test.context.transaction.TransactionalTestExecutionListener;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.*;
@TestExecutionListeners({DependencyInjectionTestExecutionListener.class, TransactionalTestExecutionListener.class})
@ActiveProfiles("test")
@SpringBootTest
@Transactional
class WalletPersistenceIntegrationTest {
    @Autowired DemoWalletService service;
    @Autowired WalletAccountRepository accounts;
    @Autowired BeneficiaryRepository beneficiaries;
    @Autowired WalletPaymentRepository payments;
    @Autowired WalletNotificationRepository notifications;
    @Test void paymentPersistsAcrossRepositories() {
        var account=accounts.save(new WalletAccount("SP900001","Integration fixture",new BigDecimal("500.00")));
        var beneficiary=beneficiaries.save(new Beneficiary("SP900002","Integration recipient"));
        var payment=service.pay(account.reference,beneficiary.reference,new BigDecimal("42.50"));
        assertEquals(0,new BigDecimal("457.50").compareTo(accounts.findById(account.reference).orElseThrow().balance));
        assertEquals(0,new BigDecimal("42.50").compareTo(beneficiaries.findById(beneficiary.reference).orElseThrow().receivedBalance));
        assertTrue(payments.findById(payment.id).isPresent());
        assertTrue(notifications.findAll().stream().anyMatch(n->n.message.contains("Integration recipient")));
    }
}
