package com.securepay.demo;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestExecutionListeners;
import org.springframework.test.context.support.DependencyInjectionTestExecutionListener;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import static org.junit.jupiter.api.Assertions.*;
@TestExecutionListeners(DependencyInjectionTestExecutionListener.class)
@ActiveProfiles({"test","legacy-test"})
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties={"spring.datasource.url=jdbc:h2:mem:securepay_http;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver","spring.datasource.username=sa","spring.datasource.password="})
class WalletHttpIntegrationTest {
    @Value("${local.server.port}") int port;
    private final HttpClient client=HttpClient.newHttpClient();
    private HttpResponse<String> request(String path,String body) throws Exception {
        var builder=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+path));
        if(body!=null) builder.header("Content-Type","application/json").POST(HttpRequest.BodyPublishers.ofString(body));
        else builder.GET();
        return client.send(builder.build(),HttpResponse.BodyHandlers.ofString());
    }
    @Test void servesDashboardAndRecordsPayment() throws Exception {
        var home=request("/",null);
        assertEquals(200,home.statusCode());
        assertTrue(home.body().contains("SecurePay"));
        var accounts=request("/api/demo/accounts",null);
        assertEquals(200,accounts.statusCode());
        assertTrue(accounts.body().contains("SP100284"));
        var payment=request("/api/demo/payments","{\"accountReference\":\"SP100284\",\"beneficiaryReference\":\"SP200381\",\"amount\":\"42.50\"}");
        assertEquals(200,payment.statusCode(),payment.body());
        var history=request("/api/demo/payments",null);
        assertEquals(200,history.statusCode());
        assertTrue(history.body().contains("42.50"));
        var matcher=java.util.regex.Pattern.compile("\"id\":\"([^\"]+)\"").matcher(payment.body());
        assertTrue(matcher.find());
        var receipt=request("/api/demo/payments/"+matcher.group(1),null);
        assertEquals(200,receipt.statusCode(),receipt.body());
        assertTrue(receipt.body().contains("42.50"));
        var notice=request("/api/demo/notifications",null);
        assertEquals(200,notice.statusCode());
        assertTrue(notice.body().contains("Rohan Mehta"));
    }
    @Test void createsAccountsAndBeneficiaries() throws Exception {
        var account=request("/api/demo/accounts","{\"name\":\"Travel savings\"}");
        assertEquals(200,account.statusCode(),account.body());
        assertTrue(account.body().contains("Travel savings"));
        var beneficiary=request("/api/demo/beneficiaries","{\"name\":\"Demo recipient\",\"reference\":\"SP200999\"}");
        assertEquals(200,beneficiary.statusCode(),beneficiary.body());
        var duplicate=request("/api/demo/beneficiaries","{\"name\":\"Demo recipient\",\"reference\":\"SP200999\"}");
        assertEquals(400,duplicate.statusCode());
    }


    @Test void declinedPaymentLeavesWalletUnchanged() throws Exception {
        var before=request("/api/demo/accounts",null).body();
        var ledger=request("/api/demo/payments",null).body();
        var notices=request("/api/demo/notifications",null).body();
        var response=request("/api/demo/payments",
            "{\"accountReference\":\"SP100284\",\"beneficiaryReference\":\"SP200381\",\"amount\":\"999999\"}");
        assertEquals(400,response.statusCode());
        assertTrue(response.body().contains("Insufficient funds"));
        assertEquals(before,request("/api/demo/accounts",null).body());
        assertEquals(ledger,request("/api/demo/payments",null).body());
        assertEquals(notices,request("/api/demo/notifications",null).body());
    }
}
