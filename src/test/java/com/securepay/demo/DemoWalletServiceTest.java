package com.securepay.demo;
import com.securepay.account.*;
import com.securepay.beneficiary.*;
import com.securepay.payment.*;
import com.securepay.notification.*;
import org.junit.jupiter.api.Test;
import java.lang.reflect.Proxy;
import java.math.BigDecimal;
import java.util.*;
import java.util.function.BiFunction;
import static org.junit.jupiter.api.Assertions.*;
class DemoWalletServiceTest {
    private static <T> T repository(Class<T> type,BiFunction<String,Object[],Object> behavior) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(),new Class<?>[]{type},
            (proxy,method,args)->behavior.apply(method.getName(),args)));
    }
    @Test void recordsDebitAndRecipientCredit() {
        var account=new WalletAccount("SP100284","Savings",new BigDecimal("1000.00"));
        var recipient=new Beneficiary("SP200381","Rohan");
        var recorded=new ArrayList<String>();
        var accounts=repository(WalletAccountRepository.class,(m,a)->m.equals("findForUpdate")?Optional.of(account):a[0]);
        var beneficiaries=repository(BeneficiaryRepository.class,(m,a)->m.equals("findForUpdate")?Optional.of(recipient):a[0]);
        var payments=repository(WalletPaymentRepository.class,(m,a)->{recorded.add("payment");return a[0];});
        var notices=repository(WalletNotificationRepository.class,(m,a)->{recorded.add("notice");return a[0];});
        var service=new DemoWalletService(accounts,beneficiaries,payments,notices);
        var payment=service.pay(account.reference,recipient.reference,new BigDecimal("125.50"));
        assertEquals(new BigDecimal("874.50"),account.balance);
        assertEquals(new BigDecimal("125.50"),recipient.receivedBalance);
        assertEquals(new BigDecimal("125.50"),payment.amount);
        assertEquals(List.of("payment","notice"),recorded);
    }
    @Test void insufficientFundsDoesNotRecordPayment() {
        var account=new WalletAccount("SP100284","Savings",new BigDecimal("10.00"));
        var recipient=new Beneficiary("SP200381","Rohan");
        var accounts=repository(WalletAccountRepository.class,(m,a)->Optional.of(account));
        var beneficiaries=repository(BeneficiaryRepository.class,(m,a)->Optional.of(recipient));
        var payments=repository(WalletPaymentRepository.class,(m,a)->{throw new AssertionError("Unexpected payment write");});
        var notices=repository(WalletNotificationRepository.class,(m,a)->{throw new AssertionError("Unexpected notification write");});
        var service=new DemoWalletService(accounts,beneficiaries,payments,notices);
        assertThrows(IllegalArgumentException.class,()->service.pay(account.reference,recipient.reference,new BigDecimal("20")));
        assertEquals(new BigDecimal("10.00"),account.balance);
        assertEquals(new BigDecimal("0.00"),recipient.receivedBalance);
    }
    @Test void duplicateBeneficiaryIsRejected() {
        var beneficiaries=repository(BeneficiaryRepository.class,(m,a)->{if(m.equals("existsById"))return true;throw new AssertionError();});
        var service=new DemoWalletService(null,beneficiaries,null,null);
        assertThrows(IllegalArgumentException.class,()->service.addBeneficiary("Rohan","SP200381"));
    }
}
