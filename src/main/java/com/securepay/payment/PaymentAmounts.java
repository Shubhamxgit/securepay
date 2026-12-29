package com.securepay.payment;
import java.math.BigDecimal;
import java.math.RoundingMode;
public final class PaymentAmounts {
    private PaymentAmounts() {}
    public static BigDecimal normalize(BigDecimal amount) {
        if (amount == null || amount.compareTo(new BigDecimal("0.01")) < 0 || amount.compareTo(new BigDecimal("99999999999999999.99")) > 0)
            throw new IllegalArgumentException("Enter a positive amount within the supported range.");
        try { return amount.setScale(2, RoundingMode.UNNECESSARY); }
        catch (ArithmeticException ex) { throw new IllegalArgumentException("Use at most two decimal places."); }
    }
    public static BigDecimal subtract(BigDecimal balance, BigDecimal amount) {
        BigDecimal result=balance.subtract(normalize(amount));
        if(result.signum()<0) throw new IllegalArgumentException("Insufficient funds.");
        return result;
    }
}
