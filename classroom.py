from http.server import BaseHTTPRequestHandler, HTTPServer
import json


class Fixture(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/v1/assess":
            return self.send_error(404)
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        score, level, action = {
            350: (35, "LOW", "APPROVED"),
            550: (55, "MEDIUM", "VERIFY"),
            650: (65, "HIGH", "VERIFY"),
            750: (75, "HIGH", "VERIFY"),
            850: (85, "VERY_HIGH", "REJECTED")
        }.get(data["amount"], (10, "LOW", "APPROVED"))
        result = dict(modelVersion="securepay-behaviour-v2-classroom", featureVersion="wallet-v2",
                      historyCount=data["historyCount"], riskIndex=score, fraudProbabilityPct=score,
                      recommendedAction=action, riskLevel=level, observations=[],
                      reasons=["Classroom fixture for testing the payment policy."])
        body = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("0.0.0.0", 8000), Fixture).serve_forever()
