from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Tuple
from difflib import SequenceMatcher


SCAM_PATTERNS = {
    "otp_request": [
        r"\botp\b",
        r"\bone time password\b",
        r"\bpasscode\b",
        r"otp bolo",
        r"otp share",
        r"otp bata",
        r"\boti\b",
        r"\bauti\b",
    ],
    "kyc_threat": [
        r"kyc",
        r"account block",
        r"account band",
        r"suspend",
        r"verify immediately",
        r"turant",
    ],
    "credential_request": [
        r"pin",
        r"cvv",
        r"card number",
        r"login details",
        r"password",
    ],
    "urgency_threat": [
        r"immediately",
        r"last warning",
        r"within \d+ minutes",
        r"abhi",
        r"5 minute",
        r"urgent",
    ],
    "refund_prize": [
        r"refund",
        r"prize",
        r"lottery",
        r"reward",
    ],
}

FUZZY_KEYWORDS = {
    "otp_request": ["otp", "oti", "auti", "passcode"],
    "kyc_threat": ["kyc", "verify", "verification", "block", "freeze", "suspend"],
    "credential_request": ["pin", "cvv", "password", "card"],
    "urgency_threat": ["urgent", "immediately", "turant", "abhi", "warning"],
    "refund_prize": ["refund", "prize", "lottery", "reward"],
}

WEIGHTS = {
    "otp_request": 0.35,
    "kyc_threat": 0.25,
    "credential_request": 0.2,
    "urgency_threat": 0.15,
    "refund_prize": 0.1,
}


@dataclass
class TextPrediction:
    prob_scam: float
    feature_hits: Dict[str, int]


class ScamTextClassifier:
    def __init__(self) -> None:
        self.patterns = {
            key: [re.compile(pat, re.IGNORECASE) for pat in pats]
            for key, pats in SCAM_PATTERNS.items()
        }

    @classmethod
    def load(cls) -> "ScamTextClassifier":
        return cls()

    def predict(self, transcript: str) -> TextPrediction:
        hits = {}
        score = 0.0
        tokens = re.findall(r"[a-zA-Z]+", transcript.lower())
        for feature, regexes in self.patterns.items():
            count = sum(1 for r in regexes if r.search(transcript))
            fuzzy_hits = 0
            for keyword in FUZZY_KEYWORDS.get(feature, []):
                for token in tokens:
                    ratio = SequenceMatcher(None, token, keyword).ratio()
                    threshold = 0.7 if len(keyword) <= 3 else 0.75
                    if ratio >= threshold:
                        fuzzy_hits += 1
                        break
            count += fuzzy_hits
            hits[feature] = count
            if count:
                score += WEIGHTS.get(feature, 0.05) * min(count, 2)
        prob = min(1.0, score)
        return TextPrediction(prob_scam=prob, feature_hits=hits)

    def top_features(self, feature_hits: Dict[str, int], limit: int = 3) -> List[Tuple[str, int]]:
        ranked = sorted(feature_hits.items(), key=lambda x: x[1], reverse=True)
        return [item for item in ranked if item[1] > 0][:limit]
