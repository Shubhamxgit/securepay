package com.securepay.wallet;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.securepay.wallet.PaymentBands.Band.*;
class PaymentBandsTest {
 @Test void boundaries(){
  String[] values={"0","39.99","40","59.99","60","80","80.01","100"};
  Object[] expected={APPROVE,APPROVE,WARN,WARN,OTP,OTP,REJECT,REJECT};
  for(int i=0;i<values.length;i++)assertEquals(expected[i],PaymentBands.classify(new BigDecimal(values[i])));
  assertThrows(IllegalArgumentException.class,()->PaymentBands.classify(new BigDecimal("101")));
 }
}
