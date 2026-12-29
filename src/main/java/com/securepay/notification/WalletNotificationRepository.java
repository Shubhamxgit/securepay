package com.securepay.notification;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
public interface WalletNotificationRepository extends JpaRepository<WalletNotification,String> {
    List<WalletNotification> findAllByOrderByCreatedAtDesc();
}
