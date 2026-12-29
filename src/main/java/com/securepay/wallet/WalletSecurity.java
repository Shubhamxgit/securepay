package com.securepay.wallet;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import java.util.Base64;
import org.springframework.context.annotation.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.core.env.Environment;
import org.springframework.http.HttpMethod;
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class WalletSecurity {
    @Bean BCryptPasswordEncoder passwords() { return new BCryptPasswordEncoder(12); }

    @Bean SecretKey signingKey(@Value("${SECUREPAY_JWT_KEY:}") String key) throws Exception {
        if (key.isBlank()) return KeyGenerator.getInstance("HmacSHA256").generateKey();
        byte[] bytes = Base64.getDecoder().decode(key);
        if (bytes.length < 32) throw new IllegalStateException("Use at least 32 random key bytes");
        return new SecretKeySpec(bytes,"HmacSHA256");
    }

    @Bean JwtEncoder encoder(SecretKey key) { return new NimbusJwtEncoder(new ImmutableSecret<>(key)); }
    @Bean JwtDecoder decoder(SecretKey key) {
        var decoder = NimbusJwtDecoder.withSecretKey(key).build();
        var times = new JwtTimestampValidator(java.time.Duration.ZERO);
        decoder.setJwtValidator(new org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator<>(
            times, new JwtIssuerValidator("securepay")));
        return decoder;
    }

    @Bean SecurityFilterChain security(HttpSecurity http, Environment env) throws Exception {
        // Stateless bearer tokens only. No authentication cookies.
        return http.csrf(c -> c.disable())
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> {
                a.requestMatchers(HttpMethod.GET,"/","/index.html","/banking.js","/banking.css","/wallet.mjs","/api/health").permitAll();
                a.requestMatchers(HttpMethod.POST,"/api/auth/register","/api/auth/login").permitAll();
                if (env.matchesProfiles("legacy-test")) a.requestMatchers("/api/demo/**").permitAll();
                a.anyRequest().authenticated();
            })
            .headers(h -> h.contentSecurityPolicy(c -> c.policyDirectives("default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")))
            .oauth2ResourceServer(o -> o.jwt(withDefaults())).build();
    }
}
