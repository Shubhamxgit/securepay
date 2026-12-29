package com.securepay.demo;
import com.securepay.account.*;
import com.securepay.beneficiary.*;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.math.BigDecimal;
@Configuration
@org.springframework.boot.autoconfigure.condition.ConditionalOnClass(name="org.junit.jupiter.api.Test")
@org.springframework.context.annotation.Profile("legacy-test")
public class DemoSeed {
    @Bean
    CommandLineRunner seedDemo(WalletAccountRepository accounts,BeneficiaryRepository beneficiaries) {
        return args -> {
            if(accounts.count()==0) {
                accounts.save(new WalletAccount("SP100284","Savings account",new BigDecimal("84250.50")));
                accounts.save(new WalletAccount("SP100619","Everyday account",new BigDecimal("12400.00")));
            }
            if(beneficiaries.count()==0) {
                beneficiaries.save(new Beneficiary("SP200381","Rohan Mehta"));
                beneficiaries.save(new Beneficiary("SP200572","Priya Kapoor"));
            }
        };
    }
}
