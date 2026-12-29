import unittest
from io import BytesIO
from base64 import b64encode
import qrcode
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)
sample = dict(amount=500, historyCount=0, meanAmount=None, priorRecipient=0, recent10m=0,
              count24h=0, total24h=0, count7d=0, total7d=0, count30d=0, total30d=0,
              gapSeconds=None, distinctRecipients=0)


class Checks(unittest.TestCase):
    def test_cold(self):
        result = client.post("/v1/assess", json=sample).json()
        self.assertEqual(result["riskIndex"], 10)
        self.assertIsNone(result["fraudProbabilityPct"])
        self.assertIn("Limited history", result["reasons"][0])

    def test_behavior(self):
        result = client.post("/v1/assess", json=dict(sample, historyCount=4, meanAmount=100,
                           recent10m=3, priorRecipient=2)).json()
        self.assertEqual(result["riskIndex"], 65)
        self.assertEqual(result["recommendedAction"], "ON_HOLD")

    def test_validation(self):
        self.assertEqual(client.post("/v1/assess", json=dict(sample, amount=-1)).status_code, 422)
        for body in [{"image":"YWJj"},{"text":"javascript:demo"},{"text":"securepay://pay?to=A&to=B&amount=1"},{}]:
            self.assertEqual(client.post("/v1/scan",json=body).status_code,400)

    def test_image(self):
        img=BytesIO()
        qrcode.make("https://example.invalid/demo").save(img,format="PNG")
        result=client.post("/v1/scan",json={"image":b64encode(img.getvalue()).decode()})
        self.assertEqual(result.json()["subject"],"example.invalid")

    def test_url(self):
        r=client.post("/v1/scan",json={"text":"http://demo@192.0.2.1:8081/"})
        self.assertEqual(len(r.json()["warnings"]),4)

    def test_mismatch(self):
        data=dict(text="securepay://pay?to=SP1234567890ABCDEF&amount=10",expectedAmount="5")
        self.assertEqual(len(client.post("/v1/scan",json=data).json()["warnings"]),2)
        data.update(expectedAmount="10.00",expectedRecipient="SP1234567890ABCDEF")
        self.assertEqual(client.post("/v1/scan",json=data).json()["warnings"],[])
