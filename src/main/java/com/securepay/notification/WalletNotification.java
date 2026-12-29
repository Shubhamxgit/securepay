package com.securepay.notification;
import jakarta.persistence.*;
import java.time.Instant;
@Entity
@Table(name="wallet_notifications")
public class WalletNotification {
    @Id public String id;
    public String message;
    public Instant createdAt;
    protected WalletNotification() {}
    public WalletNotification(String id,String message,Instant createdAt) {
        this.id=id; this.message=message; this.createdAt=createdAt;
    }
}
