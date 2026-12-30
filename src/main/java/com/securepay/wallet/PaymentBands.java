package com.securepay.wallet;

import java.math.BigDecimal;

final class PaymentBands {
    private PaymentBands() {}
    static final int WARN_FROM=40, OTP_FROM=60, OTP_THROUGH=80;
    enum Band { APPROVE, WARN, OTP, REJECT }
    static Band classify(BigDecimal percent) {
        if (percent == null || percent.signum() < 0 || percent.compareTo(BigDecimal.valueOf(100)) > 0)
            throw new IllegalArgumentException("Invalid probability");
        if (percent.compareTo(BigDecimal.valueOf(WARN_FROM)) < 0) return Band.APPROVE;
        if (percent.compareTo(BigDecimal.valueOf(OTP_FROM)) < 0) return Band.WARN;
        if (percent.compareTo(BigDecimal.valueOf(OTP_THROUGH)) <= 0) return Band.OTP;
        return Band.REJECT;
    }
}
