import re

from .schemas import FieldLabel, Risk

RISK_PATTERNS: dict[Risk, re.Pattern[str]] = {
    "legal": re.compile(r"裁判所|訴訟|立退|退去命令|契約解除|eviction|court order", re.I),
    "immigration": re.compile(r"在留|入管|出入国|visa|immigration", re.I),
    "medical": re.compile(r"診断|処方|検査結果|投薬|prescription|diagnosis", re.I),
    "threatening": re.compile(r"最終通告|差押|強制執行|seizure|final notice", re.I),
    "money": re.compile(r"納付|請求|振込|支払|円|¥|payment|invoice|tax", re.I),
}
RISK_ORDER: tuple[Risk, ...] = ("legal", "immigration", "medical", "threatening", "money")

KIND_PATTERNS = [
    (
        re.compile(
            r"(?:運転\s*)?免許\s*(?:証\s*)?更新\s*(?:の\s*)?(?:お知らせ|通知|連絡)\s*(?:書|はがき)?|"
            r"\bdriver(?:['’]s)?\s+licen[cs]e\s+renewal\s+(?:notice|notification)\b",
            re.I,
        ),
        "driver’s license renewal notice",
    ),
    (re.compile(r"再配達|不在連絡票|お届け|redelivery|delivery", re.I), "delivery notice"),
    (re.compile(r"ごみ|ゴミ|資源|収集|garbage|recycling", re.I), "waste collection notice"),
    (re.compile(r"断水|停電|点検|工事|maintenance|water outage", re.I), "maintenance notice"),
    (re.compile(r"納付|請求|振込|支払|payment|invoice", re.I), "payment notice"),
    (re.compile(r"区役所|市役所|役場|ward office|city office", re.I), "local government notice"),
]

MIN_PHONE_DIGITS = 10
PHONE_LABEL = re.compile(
    r"(?:電話番号|電話|お?[問間]い?合わ?せ先|連絡先|(?<![a-z0-9])TEL\.?)\s*[:：]?\s*\Z",
    re.I,
)
TRACKING_LABEL = re.compile(r"(?:お?[問間]い?合わ?せ)?伝票番号\s*[:：]?\s*\Z")
PHONE_LIST_SEPARATOR = re.compile(r"\s*[/／、,，]\s*")

FIELD_PATTERNS: dict[FieldLabel, re.Pattern[str]] = {
    "Date": re.compile(
        r"令和\s*\d{1,2}年\s*\d{1,2}月\s*\d{1,2}日|"
        r"(?<!\d)\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日|"
        r"(?<!\d)\d{4}[/-]\d{1,2}[/-]\d{1,2}(?!\d)|\d{1,2}月\s*\d{1,2}日"
    ),
    "Amount": re.compile(r"[¥￥]\s?[\d,]+|[\d,]+\s?円"),
    "Tracking number": re.compile(
        r"(?<![a-zA-Z0-9_－-])(?:\d{4}[-－]\d{4}[-－]\d{4}|\d{12})(?![a-zA-Z0-9_－-])"
    ),
    "Phone": re.compile(r"(?<!\d)0\d{1,4}[-‐–]?\d{1,4}[-‐–]?\d{3,4}(?![\da-zA-Z_]|[-‐–－−]\w)"),
}

HIGH_RISK: frozenset[Risk] = frozenset({"legal", "immigration", "medical", "threatening"})
