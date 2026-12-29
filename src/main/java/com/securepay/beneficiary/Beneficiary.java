package com.securepay.beneficiary;
import jakarta.persistence.*;
import java.math.BigDecimal;
@Entity
@Table(name="beneficiaries")
public class Beneficiary {
    @Id public String reference;
    @Column(nullable=false) public String name;
    @Column(nullable=false, precision=19, scale=2) public BigDecimal receivedBalance = new BigDecimal("0.00");
    protected Beneficiary() {}
    public Beneficiary(String reference,String name) { this.reference=reference; this.name=name; }
}
