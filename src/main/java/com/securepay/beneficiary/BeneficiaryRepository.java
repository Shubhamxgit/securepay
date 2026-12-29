package com.securepay.beneficiary;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import jakarta.persistence.LockModeType;
import java.util.Optional;
public interface BeneficiaryRepository extends JpaRepository<Beneficiary,String> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select b from Beneficiary b where b.reference = :reference")
    Optional<Beneficiary> findForUpdate(@Param("reference") String reference);
}
