package com.securepay.wallet;

import java.math.BigDecimal;
import java.time.*;
import java.util.*;

/** Decision safeguards for a benchmark score. The original score is retained in the receipt. */
final class PaymentContextPolicy {
    private PaymentContextPolicy() {}
    record Event(BigDecimal amount, String recipient, OffsetDateTime time) {}
    record Context(boolean dailyPattern, boolean monthlyRecipient, boolean rapidActivity,
                   boolean newRecipient, boolean unusualAmount, int historyCount) {}
    record Decision(PaymentBands.Band band, String reason) {}

    private static boolean similar(BigDecimal amount, BigDecimal previous) {
        return previous.signum()>0 && amount.subtract(previous).abs()
            .compareTo(previous.multiply(new BigDecimal("0.20")))<=0;
    }

    static Context context(BigDecimal amount, String recipient, OffsetDateTime now,
                           List<Event> history, Assessment.Features features) {
        // History contains completed payments strictly before this assessment.
        var week=history.stream().filter(e->!e.time().isBefore(now.minusDays(7))).toList();
        var matchingDays=new HashSet<LocalDate>();
        for(var e:week) if(similar(amount,e.amount()))
            matchingDays.add(e.time().withOffsetSameInstant(ZoneOffset.UTC).toLocalDate());
        long matching=week.stream().filter(e->similar(amount,e.amount())).count();
        var last=history.stream().map(Event::time).max(Comparator.naturalOrder());
        boolean daily=matchingDays.size()>=3 && matching*10>=week.size()*7 && last.isPresent()
            && !last.get().isAfter(now.minusHours(12)) && !last.get().isBefore(now.minusHours(36));
        boolean monthly=history.stream().anyMatch(e->e.recipient().equals(recipient)
            && !e.time().isBefore(now.minusDays(35)) && !e.time().isAfter(now.minusDays(25))
            && similar(amount,e.amount()));
        Double median=features.medianAmount();
        boolean unusual=features.historyCount()>=3 && median!=null && median>0
            && amount.compareTo(BigDecimal.valueOf(median).multiply(BigDecimal.valueOf(3)))>0;
        return new Context(daily,monthly,features.recent10m()>=3,features.priorRecipient()==0,
            unusual,(int)Math.min(Integer.MAX_VALUE,features.historyCount()));
    }

    static Decision decide(BigDecimal score, Context c) {
        var band=PaymentBands.classify(score);
        if(band==PaymentBands.Band.REJECT) {
            if(c.rapidActivity() && c.newRecipient() && c.unusualAmount())
                return new Decision(PaymentBands.Band.REJECT,"High model score with rapid activity, a new recipient and an amount far above the usual median.");
            if(c.monthlyRecipient() && !c.rapidActivity())
                return new Decision(PaymentBands.Band.WARN,"Monthly payment to this recipient matches a prior amount. Confirm before paying.");
            if(c.dailyPattern() && !c.rapidActivity())
                return new Decision(PaymentBands.Band.WARN,"Amount matches a regular spending pattern. Confirm before paying.");
            return new Decision(PaymentBands.Band.OTP,"High model score without enough corroborating evidence to block. Email verification is required.");
        }
        if(band==PaymentBands.Band.OTP && c.dailyPattern() && !c.rapidActivity())
            return new Decision(PaymentBands.Band.APPROVE,"Amount and timing match regular spending with no rapid activity.");
        return new Decision(band,"Model score and payment context support the "+band+" decision.");
    }
}
