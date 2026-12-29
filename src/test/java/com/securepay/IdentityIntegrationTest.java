package com.securepay;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.*;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestExecutionListeners;
import org.springframework.test.context.support.DependencyInjectionTestExecutionListener;
import java.net.URI;
import java.net.http.*;
import java.util.UUID;
import java.time.Instant;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties={"spring.datasource.url=jdbc:h2:mem:auth;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver","spring.datasource.username=sa","spring.datasource.password="})
@ActiveProfiles("test")
@TestExecutionListeners(DependencyInjectionTestExecutionListener.class)
class IdentityIntegrationTest {
    @Value("${local.server.port}") int port;
    @Autowired JdbcTemplate db;
    @Autowired JwtEncoder encoder;
    @Autowired BCryptPasswordEncoder hash;
    private final HttpClient client=HttpClient.newHttpClient();
    private HttpRequest.Builder request(String path){
        return HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+"/api/"+path));
    }
    @Test void registrationStoresOnlyHash() throws Exception {
        String password=UUID.randomUUID().toString();
        String body="""
            {"email":"alice@example.invalid","password":"%s","name":"Alice"}
            """.formatted(password);
        var response=client.send(request("auth/register").header("Content-Type","application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body)).build(),HttpResponse.BodyHandlers.ofString());
        assertEquals(201,response.statusCode());
        String stored=db.queryForObject("select password_hash from sp_user where email='alice@example.invalid'",String.class);
        assertNotEquals(password,stored);
        assertTrue(hash.matches(password,stored));
        assertFalse(response.body().contains(password));
        assertFalse(response.body().contains(stored));
    }
    @Test void expiredTokenAndAnonymousLegacyAccessDenied() throws Exception {
        var claims=JwtClaimsSet.builder().issuer("securepay").subject(UUID.randomUUID().toString())
            .issuedAt(Instant.now().minusSeconds(600)).expiresAt(Instant.now().minusSeconds(5)).build();
        String token=encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(),claims)).getTokenValue();
        assertEquals(401,client.send(request("users/me").header("Authorization","Bearer "+token).build(),
            HttpResponse.BodyHandlers.discarding()).statusCode());
        assertEquals(401,client.send(request("demo/accounts").build(),HttpResponse.BodyHandlers.discarding()).statusCode());
    }
}
