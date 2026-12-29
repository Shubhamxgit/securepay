package com.securepay.account;
import jakarta.persistence.*;
import java.math.BigDecimal;
@Entity
@Table(name="wallet_accounts")
public class WalletAccount {
    @Id public String reference;
    public String name;
    @Column(nullable=false, precision=19, scale=2) public BigDecimal balance;
    protected WalletAccount() {}
    public WalletAccount(String reference, String name, BigDecimal balance) {
        this.reference=reference; this.name=name; this.balance=balance;
    }
}
