package com.securepay.payment;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.*;
class PaymentAmountsTest {
    @Test void subtractsExactDecimals() {
        assertEquals(new BigDecimal("874.50"),PaymentAmounts.subtract(new BigDecimal("1000.00"),new BigDecimal("125.50")));
    }
    @Test void rejectsInvalidAmounts() {
        for(String value:new String[]{"0","-1","1.234","1E-999999999","100000000000000000"})
            assertThrows(IllegalArgumentException.class,()->PaymentAmounts.normalize(new BigDecimal(value)));
        assertThrows(IllegalArgumentException.class,()->PaymentAmounts.normalize(null));
    }
    @Test void rejectsInsufficientFunds() {
        assertThrows(IllegalArgumentException.class,()->PaymentAmounts.subtract(new BigDecimal("1.00"),new BigDecimal("2")));
    }
}
