package com.securepay.wallet;

import java.math.BigDecimal;

final class PaymentBands {
    private PaymentBands() {}
    enum Band { APPROVE, WARN, OTP, REJECT }
    static Band classify(BigDecimal percent) {
        if (percent == null || percent.signum() < 0 || percent.compareTo(BigDecimal.valueOf(100)) > 0)
            throw new IllegalArgumentException("Invalid probability");
        if (percent.compareTo(BigDecimal.valueOf(40)) < 0) return Band.APPROVE;
        if (percent.compareTo(BigDecimal.valueOf(60)) < 0) return Band.WARN;
        if (percent.compareTo(BigDecimal.valueOf(80)) <= 0) return Band.OTP;
        return Band.REJECT;
    }
}
