package com.securepay.demo;
import com.securepay.account.*;
import com.securepay.beneficiary.*;
import com.securepay.payment.*;
import com.securepay.notification.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
@Service
public class DemoWalletService {
    private final WalletAccountRepository accounts;
    private final BeneficiaryRepository beneficiaries;
    private final WalletPaymentRepository payments;
    private final WalletNotificationRepository notifications;
    public DemoWalletService(WalletAccountRepository accounts, BeneficiaryRepository beneficiaries,
            WalletPaymentRepository payments, WalletNotificationRepository notifications) {
        this.accounts=accounts; this.beneficiaries=beneficiaries; this.payments=payments; this.notifications=notifications;
    }
    @Transactional
    public WalletPayment pay(String accountRef,String beneficiaryRef,BigDecimal rawAmount) {
        BigDecimal amount=PaymentAmounts.normalize(rawAmount);
        if(accountRef==null || beneficiaryRef==null) throw new IllegalArgumentException("Select an account and beneficiary.");
        WalletAccount account=accounts.findForUpdate(accountRef).orElseThrow(()->new IllegalArgumentException("Account not found."));
        Beneficiary beneficiary=beneficiaries.findForUpdate(beneficiaryRef).orElseThrow(()->new IllegalArgumentException("Beneficiary not found."));
        account.balance=PaymentAmounts.subtract(account.balance,amount);
        beneficiary.receivedBalance=beneficiary.receivedBalance.add(amount);
        accounts.save(account);
        beneficiaries.save(beneficiary);
        Instant now=Instant.now();
        String id="TX"+UUID.randomUUID();
        WalletPayment payment=payments.save(new WalletPayment(id,accountRef,beneficiaryRef,beneficiary.name,amount,now));
        notifications.save(new WalletNotification(UUID.randomUUID().toString(),"Payment recorded for "+beneficiary.name,now));
        return payment;
    }
    @Transactional
    public WalletAccount createAccount(String name) {
        if(name==null || name.isBlank() || name.trim().length()>80)
            throw new IllegalArgumentException("Enter an account name of up to 80 characters.");
        String reference="SP"+UUID.randomUUID().toString().replace("-","").substring(0,12).toUpperCase(java.util.Locale.ROOT);
        return accounts.save(new WalletAccount(reference,name.trim(),new BigDecimal("0.00")));
    }
    @Transactional
    public Beneficiary addBeneficiary(String name,String reference) {
        if(name==null || name.isBlank() || name.trim().length()>80 || reference==null || !reference.matches("SP[0-9]{6}"))
            throw new IllegalArgumentException("Enter a name and simulated reference such as SP200123.");
        if(beneficiaries.existsById(reference)) throw new IllegalArgumentException("Beneficiary already exists.");
        return beneficiaries.save(new Beneficiary(reference,name.trim()));
    }
}
