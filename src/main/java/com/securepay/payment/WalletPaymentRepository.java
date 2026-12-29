package com.securepay.payment;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
public interface WalletPaymentRepository extends JpaRepository<WalletPayment,String> {
    List<WalletPayment> findAllByOrderByCreatedAtDesc();
}
