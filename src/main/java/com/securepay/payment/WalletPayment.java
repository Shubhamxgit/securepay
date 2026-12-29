package com.securepay.payment;
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
@Entity
@Table(name="wallet_payments")
public class WalletPayment {
    @Id public String id;
    @Column(nullable=false) public String accountReference;
    @Column(nullable=false) public String beneficiaryReference;
    @Column(nullable=false) public String beneficiaryName;
    @Column(nullable=false,precision=19,scale=2) public BigDecimal amount;
    @Column(nullable=false) public Instant createdAt;
    protected WalletPayment() {}
    public WalletPayment(String id,String account,String beneficiary,String name,BigDecimal amount,Instant createdAt) {
        this.id=id; this.accountReference=account; this.beneficiaryReference=beneficiary;
        this.beneficiaryName=name; this.amount=amount; this.createdAt=createdAt;
    }
}
