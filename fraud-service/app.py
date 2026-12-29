"""Offline assessment and lexical scanning. No payment authority or network lookups."""
from base64 import b64decode
from io import BytesIO
from ipaddress import ip_address
import re
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from fastapi import FastAPI, HTTPException
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field
import zxingcpp

app = FastAPI(title="SecurePay shadow assessment", version="2.0")
Image.MAX_IMAGE_PIXELS = 4_000_000
scorer = None
model_error = False
phishing_model = None
ml_code = os.environ.get("ML_CODE_DIR", str(Path(__file__).resolve().parent.parent / "securepay-ml" / "src"))
model_path = os.environ.get("RISK_MODEL_PATH", str(Path(__file__).resolve().parent.parent / "securepay-ml" / "models" / "selected.joblib"))
phishing_path = Path(model_path).with_name("phishing-url.joblib")
if phishing_path.is_file():
    try:
        import joblib
        sys.path.insert(0, ml_code)
        from phishing import url_features
        phishing_model = joblib.load(phishing_path)
    except Exception:
        phishing_model = None
scorer_mode = os.environ.get("RISK_SCORER", "auto")
if scorer_mode == "model" or (scorer_mode == "auto" and Path(model_path).is_file()):
    try:
        sys.path.insert(0, ml_code)
        from serve_model import Scorer
        scorer = Scorer(model_path)
    except Exception:
        # Readiness fails closed when a requested model cannot be loaded.
        model_error = True


class Features(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    amount: float = Field(gt=0)
    historyCount: int = Field(ge=0)
    meanAmount: float | None = Field(ge=0)
    priorRecipient: int = Field(ge=0)
    recent10m: int = Field(ge=0)
    count24h: int = Field(ge=0)
    total24h: float = Field(ge=0)
    count7d: int = Field(ge=0)
    total7d: float = Field(ge=0)
    count30d: int = Field(ge=0)
    total30d: float = Field(ge=0)
    gapSeconds: int | None = Field(ge=0)
    distinctRecipients: int = Field(ge=0)
    featureVersion: str | None = None
    timestamp: int | None = None
    medianAmount: float | None = Field(None, ge=0)
    stdAmount: float | None = Field(None, ge=0)
    madAmount: float | None = Field(None, ge=0)
    totalAmount: float | None = Field(None, ge=0)
    count1h: int = Field(0, ge=0)
    hourShare: float = Field(0, ge=0, le=1)


class Result(BaseModel):
    modelVersion: str
    riskIndex: int = Field(ge=0, le=100)
    reasons: list[str]
    recommendedAction: str
    fraudProbabilityPct: float | None = Field(None, ge=0, le=100)
    featureVersion: str | None = None
    riskLevel: str | None = None
    historyCount: int | None = None
    observations: list[str] = Field(default_factory=list)


@app.get("/health")
def health():
    return {"status": "UP", "mode": "model" if scorer else "unavailable" if model_error else "mock"}


@app.get("/ready")
def ready():
    if model_error:
        raise HTTPException(503, "Requested model could not be loaded.")
    return health()


@app.post("/v1/assess")
def assess(f: Features) -> Result:
    if model_error:
        raise HTTPException(503, "Requested model could not be loaded.")
    if scorer is not None:
        if f.featureVersion != "wallet-v2" or f.timestamp is None:
            raise HTTPException(422, "wallet-v2 features required.")
        try:
            return Result(**scorer.assess(f.model_dump()))
        except Exception:
            raise HTTPException(503, "Model assessment unavailable.") from None
    points, reasons = 0, []
    if f.historyCount < 3:
        reasons.append("Limited history. Personal spending comparison skipped.")
    elif f.meanAmount and f.amount > 3 * f.meanAmount:
        points += 35
        reasons.append(f"Amount is {f.amount / f.meanAmount:.1f} times your earlier average.")
    if f.priorRecipient == 0:
        points += 10
        reasons.append("No earlier completed payment to this recipient.")
    if f.recent10m >= 3:
        points += 30
        reasons.append(f"{f.recent10m} completed payments in ten minutes.")
    if f.amount >= 5000:
        points += 90 if f.amount >= 50000 else 60 if f.amount >= 20000 else 30
        reasons.append("Amount reached a simulated INR review band.")
    action = ("REJECTED" if points >= 90 else "ON_HOLD" if points >= 60
              else "VERIFY" if points >= 30 else "APPROVED")
    return Result(modelVersion="mock-v1", riskIndex=min(100, points),
                  recommendedAction=action, reasons=reasons or ["No mock signal triggered."])


class Scan(BaseModel):
    text: str | None = Field(None, max_length=2048)
    image: str | None = Field(None, max_length=1400000)
    expectedRecipient: str | None = Field(None, max_length=24)
    expectedAmount: str | None = Field(None, max_length=24)


class PhishingResult(BaseModel):
    modelVersion: str
    modelScore: float = Field(ge=0, le=1, allow_inf_nan=False)
    flagged: bool


class ScanResult(BaseModel):
    kind: str
    subject: str
    warnings: list[str]
    phishingAssessment: PhishingResult | None = None


def decode(encoded):
    try:
        raw = b64decode(encoded, validate=True)
        if len(raw) > 1048576:
            raise ValueError()
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as img:
            if img.width * img.height > 4000000 or getattr(img, "n_frames", 1) != 1:
                raise ValueError()
            codes = zxingcpp.read_barcodes(img.convert("RGB"), formats=zxingcpp.BarcodeFormat.QRCode)
            if len(codes) != 1 or not codes[0].valid:
                raise ValueError()
            return codes[0].bytes.decode("utf-8")
    except Exception:
        raise HTTPException(400, "Use one readable QR in a PNG or JPEG.") from None


@app.post("/v1/scan", response_model=ScanResult)
def scan(req: Scan):
    if bool(req.image) == bool(req.text):
        raise HTTPException(400, "Provide one input.")
    text = decode(req.image) if req.image else req.text
    if len(text) > 2048 or any(ord(c) < 33 for c in text) or "\\" in text:
        raise HTTPException(400, "Invalid characters.")
    try:
        url = urlsplit(text)
        host = url.hostname
        port = url.port
        if url.scheme == "securepay" and url.netloc == "pay" and not url.path and not url.fragment:
            params = parse_qs(url.query, strict_parsing=True, keep_blank_values=True, max_num_fields=2)
            if set(params) != {"to", "amount"}:
                raise ValueError()
            to, amount = params["to"][0], params["amount"][0]
            if not re.fullmatch(r"SP[A-F0-9]{16}", to) or not re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,2})?", amount):
                raise ValueError()
            from decimal import Decimal
            if Decimal(amount) <= 0:
                raise ValueError()
            flags = []
            if to != req.expectedRecipient:
                flags.append("Recipient missing or different from your selection.")
            if not req.expectedAmount or Decimal(amount) != Decimal(req.expectedAmount):
                flags.append("Amount missing or different from your entry.")
            return {"kind": "Payment", "subject": f"{to} / INR {amount}", "warnings": flags}
        if url.scheme not in ("https", "http") or not host or "%" in url.netloc:
            raise ValueError()
        flags = []
        if url.scheme != "https":
            flags.append("Unencrypted HTTP link.")
        if url.username is not None:
            flags.append("Link contains user information before the host.")
        if port is not None and port not in (80, 443):
            flags.append("Unusual port.")
        if not host.isascii() or "xn--" in host:
            flags.append("Internationalized domain. Check spelling carefully.")
        try:
            ip_address(host)
            flags.append("IP address instead of a domain.")
        except ValueError:
            if not re.fullmatch(r"[a-z0-9.-]+", host.encode("idna").decode()) or "." not in host:
                raise ValueError()
        finding = {"kind": "URL", "subject": host.encode("idna").decode(), "warnings": flags}
        if phishing_model is not None:
            try:
                score = float(phishing_model["model"].predict_proba([url_features(text)])[0, 1])
                finding["phishingAssessment"] = dict(modelVersion="phiusiil-url-v1",
                    modelScore=score, flagged=score > phishing_model["threshold"])
            except Exception:
                finding["warnings"].append("URL model assessment unavailable.")
        return finding
    except (ValueError, ArithmeticError, UnicodeError):
        raise HTTPException(400, "Unsupported or ambiguous simulated payload.") from None
