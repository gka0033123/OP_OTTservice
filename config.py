# config.py
import os
from dotenv import load_dotenv

load_dotenv()

# 환경 변수 로드
TMDB_KEY = os.getenv("TMDB_API_KEY")
YOUTUBE_KEY = os.getenv("YOUTUBE_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
USER_DATA_FILE = "users.json"

# OTT 요금제 데이터
OTT_PLANS = {
    "Netflix": {"월간: 광고형 스탠다드": 7000, "월간: 스탠다드": 13500, "월간: 프리미엄": 17000},
    "Disney+": {"월간: 스탠다드": 9900, "월간: 프리미엄": 13900, "연간: 스탠다드":99000, "연간: 프리미엄":139000},
    "Wavve": {"월간: 광고형 스탠다드": 5500, "월간: 베이직": 7900, "연간: 베이직": 79000, "월간: 스탠다드": 10900, "연간: 스탠다드":109000, "연간: 프리미엄":13900, "연간: 프리미엄":139000},
    "TVING": {"월간: 광고형 스탠다드": 5500, "월간: 베이직": 7000, "연간: 베이직": 79000, "월간: 스탠다드": 10900, "연간: 스탠다드":109000, "연간: 프리미엄":13900, "연간: 프리미엄":139000},
    "Prime Video": {"월간: 월정액": 5500},
    "Apple TV+": {"월간: Standard": 6500},
    "Watcha": {"월간: 베이직": 7900, "월간: 프리미엄": 12900},
    "Coupang Play": {"월간: 로켓와우": 4990},
    "기타": {"월간: 기본": 0}
}

def normalize_ott_name(name):
    """OTT 이름을 소문자로 변환하고 공백, 특수문자 등을 통일합니다."""
    name = name.lower().replace(" ", "").replace(".", "")
    name = name.replace("plus", "+")
    name = name.replace("amazon", "")
    name = name.replace("korea", "")
    if name.startswith("primevideo") or name.startswith("prime"):
         name = "primevideo"
    return name