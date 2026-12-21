"""데모 모드 데이터 — GenRank.com 공개 2026-51주(에디션 2026-12-13) 자료 기반.

GENRANK_API_KEY 가 없을 때 API v2 응답 스키마를 그대로 흉내 내는 백엔드가 사용한다.
- 외식 프랜차이즈(services-restaurant-brands)와 카페 및 베이커리(places-cafes)의
  순위·점수·8주 추이·AI 서비스별 언급·함께 언급된 브랜드·자주 인용된 출처·질문별 AI 답변은
  GenRank.com 공개 자료에서 확인한 2026-51주 값을 중심으로 구성했다.
- 공개 자료에 없는 세부 칸(일부 AI별 언급 수, 질문별 주간 점수, 지역 예시 등)은
  서비스 시연을 위해 같은 표와 일관되게 채운 '데모 보완값'이며, 화면 곳곳에 데모 모드임을 표시한다.
"""

from __future__ import annotations

EDITION = {
    "week_start": "2026-12-13",
    "previous_week": "2026-12-06",
    "edition_label": "2026-51",
    "methodology_version": "7.1",
    "generated_at": "2026-12-14T02:10:00+09:00",
}

# 2026-44 ~ 2026-51 (일요일 시작)
WEEKS = [
    "2026-10-25", "2026-11-01", "2026-11-08", "2026-11-15",
    "2026-11-22", "2026-11-29", "2026-12-06", "2026-12-13",
]

# 측정 패널 (가중치 합 1.00). 데모의 model_id 는 읽기 쉽게 만든 식별자이며,
# 실 API 연결 시 /models 응답의 실제 model_id 로 자동 대체된다.
MODELS = [
    {"model_id": "openai/gpt-6-luna", "name": "ChatGPT", "detail_name": "GPT-6 Luna", "provider": "OpenAI", "weight": 0.25, "web_search": True, "collection": "api"},
    {"model_id": "naver/ai-briefing", "name": "네이버 AI 브리핑", "detail_name": "네이버 AI 브리핑", "provider": "네이버", "weight": 0.23, "web_search": True, "collection": "serp"},
    {"model_id": "anthropic/claude-haiku-5.5", "name": "Claude", "detail_name": "Claude Haiku 5.5", "provider": "Anthropic", "weight": 0.19, "web_search": True, "collection": "api"},
    {"model_id": "google/gemini-3.5-flash-lite", "name": "Gemini", "detail_name": "Gemini 3.5 Flash-Lite", "provider": "Google", "weight": 0.16, "web_search": True, "collection": "api"},
    {"model_id": "google/ai-overview", "name": "구글 AI 개요", "detail_name": "구글 AI 개요", "provider": "Google", "weight": 0.09, "web_search": True, "collection": "serp"},
    {"model_id": "naver/ai-tab", "name": "네이버 AI탭", "detail_name": "네이버 AI탭", "provider": "네이버", "weight": 0.08, "web_search": True, "collection": "serp"},
]
MODEL_IDS = [m["model_id"] for m in MODELS]

# ---------------------------------------------------------------------------
# 엔티티 식별자 (데모용 사람이 읽기 쉬운 id)
# ---------------------------------------------------------------------------
ENTITY_IDS = {
    # 외식 프랜차이즈
    "맘스터치": "moms-touch",
    "버거킹": "burger-king",
    "동대문 엽기떡볶이": "yeopgi-tteokbokki",
    "샐러디": "salady",
    "bhc": "bhc",
    "BBQ": "bbq",
    "탕화쿵푸마라탕": "tanghuo-kungfu",
    "교촌치킨": "kyochon",
    "신전떡볶이": "sinjeon",
    "파파존스": "papa-johns",
    "가장맛있는족발": "best-jokbal",
    "메가커피": "mega-coffee",
    "피자스쿨": "pizza-school",
    "굽네치킨": "goobne",
    "청년다방": "cheongnyeon-dabang",
    "도미노피자": "dominos",
    "맥도날드": "mcdonalds",
    "원할머니 보쌈족발": "wonhalmoni",
    "처갓집양념치킨": "cheogajip",
    "마왕족발": "mawang-jokbal",
    "라화쿵푸": "lahua-kungfu",
    "롯데리아": "lotteria",
    "60계치킨": "60gye",
    "더맛있는족발보쌈": "the-tasty-jokbal",
    "노랑통닭": "norang-tongdak",
    "라홍방마라탕": "lahongbang",
    "두끼": "dookki",
    "페리카나": "pelicana",
    "우리할매떡볶이": "uri-halmae",
    "마라공방": "mara-gongbang",
    "굽네치킨": "goobne",
    "프랭크버거": "frank-burger",
    "노브랜드 버거": "nobrand-burger",
    "제스티살룬": "zesty-saloon",
    "케이에프시": "kfc",
    "파파이스": "popeyes",
    "셰이크쉑": "shakeshack",
    "파이브가이즈": "five-guys",
    # 카페 및 베이커리
    "컴포즈커피": "compose-coffee",
    "투썸": "twosome",
    "투썸플레이스": "twosome",
    "빽다방": "paikdabang",
    "성심당": "seongsimdang",
    "더벤티": "the-venti",
    "이디야": "ediya",
    "메가엠지씨커피": "mega-mgc",
    "스타벅스": "starbucks",
    "뚜레쥬르": "tous-les-jours",
    "이성당": "iseongdang",
    "폴바셋": "paul-bassett",
    "삼송빵집": "samsong-bakery",
    "파리바게뜨": "paris-baguette",
    "블루보틀": "blue-bottle",
    "테라로사": "terarosa",
    "맘모스베이커리": "mammoth-bakery",
    "텐퍼센트스페셜티커피": "tenpercent",
    "디저트39": "dessert39",
    "노티드": "knotted",
    "할리스": "hollys",
    "태극당": "taegeukdang",
    "옵스": "ops",
    "풍년제과": "pungnyeon",
    "매머드익스프레스": "mammoth-express",
    "매머드커피": "mammoth-coffee",
    "런던 베이글 뮤지엄": "london-bagel",
    "문지리535": "munjiri535",
    "스타벅스 리저브": "starbucks-reserve",
    "테라로사 강남점": "terarosa-gangnam",
}

ALIASES = {
    "메가MGC커피": "메가엠지씨커피",
    "메가커피": "메가커피",
    "투썸플레이스": "투썸",
    "청년다방 (떡볶이 프랜차이즈)": "청년다방",
    "동대문 엽기떡볶이": "동대문 엽기떡볶이",
}


def entity_id(name: str) -> str:
    if name in ENTITY_IDS:
        return ENTITY_IDS[name]
    import hashlib
    return "ent-" + hashlib.md5(name.encode("utf-8")).hexdigest()[:8]


DESCRIPTIONS = {
    "맘스터치": "대한민국의 햄버거·치킨 전문 프랜차이즈. 싸이버거로 널리 알려져 있습니다.",
    "버거킹": "글로벌 햄버거 프랜차이즈로 국내에서도 매장을 운영합니다.",
    "동대문 엽기떡볶이": "떡볶이 프랜차이즈. 엽기떡볶이 브랜드로 알려져 있습니다.",
    "컴포즈커피": "2014년 설립된 대한민국의 저가 커피 프랜차이즈로, 대용량 커피를 제공합니다.",
    "투썸": "커피와 디저트를 함께 파는 카페 프랜차이즈입니다.",
    "빽다방": "저가 커피 프랜차이즈입니다.",
    "메가커피": "저가 커피 프랜차이즈입니다.",
    "메가엠지씨커피": "메가커피 계열의 커피 프랜차이즈 표기입니다.",
}

WEBSITES = {
    "맘스터치": "https://www.moms-touch.co.kr",
    "컴포즈커피": "https://composecoffee.com",
    "투썸": "https://www.twosome.co.kr",
    "빽다방": "https://www.paikdabang.com",
    "메가커피": "https://www.megacoffee.co.kr",
    "교촌치킨": "https://www.kyochon.com",
    "bhc": "https://www.bhc.co.kr",
    "BBQ": "https://www.bbq.co.kr",
    "버거킹": "https://www.burgerking.co.kr",
}

# ---------------------------------------------------------------------------
# 외식 프랜차이즈 (services-restaurant-brands) — 2026-51
# (브랜드, 점수, 2026-50 순위)
# ---------------------------------------------------------------------------
RESTAURANT_RANKING = [
    ("맘스터치", 104.4, 1), ("버거킹", 92.9, 2), ("동대문 엽기떡볶이", 92.3, 3),
    ("샐러디", 90.3, 5), ("bhc", 89.6, 9), ("BBQ", 88.1, 6),
    ("탕화쿵푸마라탕", 87.4, 4), ("교촌치킨", 81.8, 7), ("신전떡볶이", 81.6, 8),
    ("파파존스", 74.1, 10), ("가장맛있는족발", 71.7, 11), ("메가커피", 58.5, 18),
    ("피자스쿨", 57.6, 12), ("굽네치킨", 56.1, 16), ("청년다방", 53.9, 15),
    ("도미노피자", 52.6, 19), ("맥도날드", 52.6, 13), ("원할머니 보쌈족발", 49.6, 14),
    ("처갓집양념치킨", 49.0, 20), ("마왕족발", 46.8, 22), ("라화쿵푸", 45.2, 17),
    ("롯데리아", 37.5, 21), ("60계치킨", 34.6, 27), ("더맛있는족발보쌈", 34.4, 25),
    ("노랑통닭", 34.0, 24), ("라홍방마라탕", 32.9, 35), ("두끼", 32.9, 31),
    ("페리카나", 32.2, 32), ("우리할매떡볶이", 31.5, 29), ("마라공방", 31.2, 30),
]

RESTAURANT_HISTORY = {
    "맘스터치": [2, 2, 2, 4, 2, 2, 1, 1],
    "버거킹": [7, 4, 4, 3, 3, 3, 2, 2],
    "동대문 엽기떡볶이": [1, 1, 1, 1, 1, 1, 3, 3],
    "샐러디": [9, 7, 6, 6, 5, 5, 5, 4],
    "bhc": [3, 3, 3, 5, 6, 7, 9, 5],
    "BBQ": [4, 5, 5, 8, 7, 6, 6, 6],
    "탕화쿵푸마라탕": [5, 6, 8, 2, 4, 4, 4, 7],
    "교촌치킨": [8, 10, 9, 7, 9, 8, 7, 8],
    "신전떡볶이": [12, 9, 10, 11, 10, 9, 8, 9],
    "파파존스": [6, 11, 12, 10, 11, 11, 10, 10],
    "가장맛있는족발": [10, 8, 7, 9, 8, 10, 11, 11],
}

# AI 서비스별 언급 (최근 4주, 32개 답변 중 브랜드를 언급한 답변 수) — 상위 15개
RESTAURANT_MENTIONS = {
    "맘스터치": [6, 7, 7, 6, 7, 4],
    "버거킹": [4, 4, 4, 4, 4, 4],
    "동대문 엽기떡볶이": [4, 4, 6, 4, 4, 2],
    "샐러디": [5, 4, 4, 4, 4, 1],
    "bhc": [5, 4, 4, 4, 4, 6],
    "BBQ": [4, 4, 4, 1, 4, 5],
    "탕화쿵푸마라탕": [4, 4, 4, 4, 3, 0],
    "교촌치킨": [4, 4, 7, 4, 4, 4],
    "신전떡볶이": [4, 4, 4, 4, 4, 2],
    "파파존스": [4, 4, 4, 4, 4, 1],
    "가장맛있는족발": [2, 4, 5, 4, 3, 1],
    "메가커피": [3, 3, 3, 1, 4, 3],
    "피자스쿨": [4, 3, 5, 4, 4, 1],
    "굽네치킨": [4, 1, 6, 4, 4, 3],
    "청년다방": [4, 2, 4, 4, 3, 2],
}

# 함께 언급된 브랜드 (최근 4주): 브랜드 -> (언급 답변 수, [(함께 언급된 브랜드, 답변 수)...])
RESTAURANT_COMENTIONS = {
    "맘스터치": (42, [("버거킹", 26), ("맥도날드", 22), ("롯데리아", 20)]),
    "버거킹": (27, [("맘스터치", 26), ("맥도날드", 23), ("롯데리아", 20)]),
    "동대문 엽기떡볶이": (28, [("신전떡볶이", 24), ("청년다방", 21), ("우리할매떡볶이", 14)]),
    "샐러디": (24, []),
    "bhc": (28, [("교촌치킨", 25), ("BBQ", 22), ("굽네치킨", 21)]),
    "BBQ": (22, [("bhc", 22), ("교촌치킨", 21), ("굽네치킨", 17)]),
    "탕화쿵푸마라탕": (21, [("라화쿵푸", 13), ("라홍방마라탕", 12), ("마라공방", 12)]),
    "교촌치킨": (28, [("bhc", 25), ("굽네치킨", 22), ("BBQ", 21)]),
    "신전떡볶이": (24, [("동대문 엽기떡볶이", 24), ("청년다방", 21), ("우리할매떡볶이", 14)]),
    "파파존스": (24, [("피자스쿨", 23), ("도미노피자", 19)]),
    "가장맛있는족발": (22, [("마왕족발", 17), ("원할머니 보쌈족발", 15), ("더맛있는족발보쌈", 10)]),
    "메가커피": (18, [("맘스터치", 7), ("bhc", 3), ("교촌치킨", 3)]),
    "피자스쿨": (25, [("파파존스", 23), ("도미노피자", 19), ("메가커피", 1)]),
    "굽네치킨": (25, [("교촌치킨", 22), ("bhc", 21), ("처갓집양념치킨", 21)]),
    "청년다방": (21, [("신전떡볶이", 21), ("동대문 엽기떡볶이", 21), ("두끼", 12)]),
    "도미노피자": (20, [("파파존스", 19), ("피자스쿨", 19)]),
    "맥도날드": (24, [("버거킹", 23), ("맘스터치", 22), ("롯데리아", 19)]),
    "롯데리아": (20, [("맘스터치", 20), ("버거킹", 20), ("맥도날드", 19)]),
    "두끼": (12, [("신전떡볶이", 12), ("동대문 엽기떡볶이", 12), ("청년다방", 12)]),
    "우리할매떡볶이": (14, [("신전떡볶이", 14), ("동대문 엽기떡볶이", 14), ("청년다방", 11)]),
    "원할머니 보쌈족발": (17, [("가장맛있는족발", 15), ("마왕족발", 10), ("더맛있는족발보쌈", 8)]),
    "마왕족발": (18, [("가장맛있는족발", 17), ("원할머니 보쌈족발", 10), ("더맛있는족발보쌈", 8)]),
    "더맛있는족발보쌈": (11, [("가장맛있는족발", 10), ("마왕족발", 8), ("원할머니 보쌈족발", 8)]),
    "라화쿵푸": (14, [("탕화쿵푸마라탕", 13), ("라홍방마라탕", 8), ("마라공방", 8)]),
    "라홍방마라탕": (13, [("탕화쿵푸마라탕", 12), ("라화쿵푸", 8), ("마라공방", 7)]),
    "마라공방": (13, [("탕화쿵푸마라탕", 12), ("라화쿵푸", 8), ("라홍방마라탕", 7)]),
    "처갓집양념치킨": (22, [("굽네치킨", 21), ("교촌치킨", 12), ("bhc", 10)]),
}

RESTAURANT_CITATION_DOMAINS = [
    # (domain, type, responses, questions, models, by_model[6], urls)
    ("blog.naver.com", "portal", 16, 6, 5, [4, 5, 4, 2, 1, 0],
     [("https://blog.naver.com/", "네이버 블로그 — 외식 프랜차이즈 추천 정리", 9)]),
    ("a-ha.io", "community", 8, 4, 3, [0, 3, 0, 0, 3, 2],
     [("https://a-ha.io/", "아하 — 외식 프랜차이즈 추천 질문", 6)]),
    ("maninpost.com", "community", 6, 3, 3, [1, 1, 2, 1, 1, 0],
     [("https://maninpost.com/", "만인포스트 — 프랜차이즈 순위 정리", 4)]),
    ("genrank.com", "reference", 5, 3, 3, [1, 2, 1, 1, 0, 0],
     [("https://www.genrank.com/", "GenRank.com — AI 추천 순위", 5)]),
    ("youtube.com", "social", 5, 3, 3, [1, 1, 1, 1, 1, 0],
     [("https://www.youtube.com/", "유튜브 — 프랜차이즈 비교 영상", 3)]),
    ("instagram.com", "social", 3, 3, 3, [1, 0, 1, 1, 0, 0],
     [("https://www.instagram.com/", "인스타그램 — 신메뉴 소식", 2)]),
    ("jumpo.shop", "shopping", 3, 3, 3, [1, 1, 1, 0, 0, 0],
     [("https://jumpo.shop/", "줌포샵 — 메뉴 가격 비교", 2)]),
    ("map.naver.com", "directory", 3, 2, 2, [0, 1, 0, 1, 0, 1],
     [("https://map.naver.com/", "네이버 지도 — 매장 정보", 3)]),
    ("place.naver.com", "directory", 3, 2, 2, [0, 1, 0, 1, 0, 1],
     [("https://place.naver.com/", "네이버 플레이스 — 매장 리뷰", 3)]),
    ("fchamall.com", "community", 3, 3, 3, [1, 1, 1, 0, 0, 0],
     [("https://fchamall.com/", "프랜차이즈 창업 정보", 2)]),
]

RESTAURANT_CITATION_TYPES = [
    ("portal", 33), ("media", 12), ("community", 11), ("social", 9),
    ("directory", 6), ("public", 5), ("other", 86),
]

# 출처-브랜드: domain -> [(브랜드, 답변 수)...]
RESTAURANT_SOURCE_BRAND = {
    "blog.naver.com": [("맘스터치", 16), ("bhc", 15), ("교촌치킨", 13), ("BBQ", 13), ("샐러디", 12), ("동대문 엽기떡볶이", 12), ("탕화쿵푸마라탕", 10), ("버거킹", 7)],
    "a-ha.io": [("맘스터치", 9), ("탕화쿵푸마라탕", 8), ("버거킹", 8), ("bhc", 1), ("교촌치킨", 1), ("동대문 엽기떡볶이", 1)],
    "maninpost.com": [("동대문 엽기떡볶이", 6), ("탕화쿵푸마라탕", 4), ("버거킹", 2), ("맘스터치", 2), ("bhc", 1), ("교촌치킨", 1), ("BBQ", 1)],
    "jumpo.shop": [("교촌치킨", 9), ("BBQ", 6), ("bhc", 6), ("동대문 엽기떡볶이", 5), ("맘스터치", 4), ("탕화쿵푸마라탕", 1)],
    "fchamall.com": [("교촌치킨", 12), ("bhc", 11), ("BBQ", 8), ("맘스터치", 8), ("동대문 엽기떡볶이", 4), ("탕화쿵푸마라탕", 3)],
    "youtube.com": [("탕화쿵푸마라탕", 5), ("맘스터치", 3), ("샐러디", 3), ("bhc", 2), ("동대문 엽기떡볶이", 2), ("교촌치킨", 2), ("버거킹", 1), ("BBQ", 1)],
    "instagram.com": [("맘스터치", 4), ("샐러디", 4), ("버거킹", 2), ("BBQ", 2), ("교촌치킨", 2), ("bhc", 2), ("동대문 엽기떡볶이", 1), ("탕화쿵푸마라탕", 1)],
    "genrank.com": [("맘스터치", 3), ("버거킹", 2)],
    "map.naver.com": [("맘스터치", 2), ("버거킹", 1)],
    "place.naver.com": [("맘스터치", 2), ("교촌치킨", 1)],
}

# ---------------------------------------------------------------------------
# 카페 및 베이커리 (places-cafes) — 2026-51
# ---------------------------------------------------------------------------
CAFE_RANKING = [
    ("컴포즈커피", 187.4, 1), ("투썸", 180.7, 2), ("빽다방", 122.6, 4),
    ("메가커피", 114.4, 3), ("성심당", 107.8, 5), ("더벤티", 99.5, 7),
    ("이디야", 94.1, 6), ("메가엠지씨커피", 93.8, 12), ("스타벅스", 91.3, 8),
    ("뚜레쥬르", 78.1, 11), ("이성당", 76.7, 9), ("폴바셋", 74.8, 10),
    ("삼송빵집", 72.2, 13), ("파리바게뜨", 62.7, 14), ("블루보틀", 58.2, 15),
    ("테라로사", 50.8, 16), ("맘모스베이커리", 33.8, 17), ("텐퍼센트스페셜티커피", 32.3, 18),
    ("디저트39", 30.5, 19), ("노티드", 29.7, 20), ("할리스", 28.7, 21),
    ("태극당", 26.8, 22), ("옵스", 26.5, 23), ("풍년제과", 24.8, 24),
    ("매머드익스프레스", 23.2, 25), ("런던 베이글 뮤지엄", 20.6, 26), ("매머드커피", 20.1, 27),
    ("문지리535", 19.5, 28), ("스타벅스 리저브", 19.4, 29), ("테라로사 강남점", 17.9, 30),
]

CAFE_HISTORY = {
    "컴포즈커피": [2, 1, 1, 1, 1, 1, 1, 1],
    "투썸": [1, 2, 3, 3, 3, 2, 2, 2],
    "빽다방": [4, 4, 4, 4, 4, 4, 4, 3],
    "메가커피": [3, 3, 2, 2, 2, 3, 3, 4],
    "성심당": [5, 6, 6, 5, 6, 5, 5, 5],
    "더벤티": [8, 7, 8, 7, 7, 7, 7, 6],
    "이디야": [9, 8, 7, 6, 5, 6, 6, 7],
    "메가엠지씨커피": [24, 49, 70, 88, 25, 15, 12, 8],
    "스타벅스": [17, 13, 13, 12, 9, 9, 8, 9],
    "뚜레쥬르": [7, 9, 9, 8, 10, 10, 11, 10],
    "이성당": [10, 11, 11, 10, 11, 11, 9, 11],
    "폴바셋": [6, 5, 5, 9, 8, 8, 10, 12],
    "파리바게뜨": [11, 10, 10, 11, 12, 12, 14, 14],
}

CAFE_MENTIONS = {
    "컴포즈커피": [8, 12, 9, 12, 10, 5],
    "투썸": [9, 9, 12, 8, 9, 7],
    "빽다방": [6, 10, 9, 8, 9, 4],
    # 아래는 공개 표에 일부만 있어 순위와 4주 추이에 맞춰 채운 데모 보완값
    "메가커피": [5, 7, 6, 5, 6, 3],
    "성심당": [4, 5, 6, 4, 5, 4],
    "더벤티": [5, 6, 7, 5, 6, 3],
    "이디야": [6, 7, 6, 5, 5, 2],
    "메가엠지씨커피": [5, 6, 5, 6, 7, 4],
    "스타벅스": [4, 5, 4, 3, 5, 3],
    "뚜레쥬르": [3, 4, 5, 3, 4, 2],
    "이성당": [3, 4, 3, 3, 4, 2],
    "폴바셋": [3, 4, 3, 3, 3, 2],
    "파리바게뜨": [3, 3, 3, 2, 3, 1],
    "삼송빵집": [2, 3, 3, 2, 3, 2],
    "블루보틀": [2, 3, 2, 2, 2, 2],
}

CAFE_COMENTIONS = {
    "컴포즈커피": (65, [("빽다방", 54), ("더벤티", 39), ("투썸", 39)]),
    "투썸": (63, [("컴포즈커피", 39), ("스타벅스", 34), ("이디야", 32)]),
    "빽다방": (55, [("컴포즈커피", 54), ("더벤티", 37), ("이디야", 32)]),
    "더벤티": (43, [("컴포즈커피", 39), ("빽다방", 37), ("메가커피", 24)]),
    "메가커피": (40, [("컴포즈커피", 30), ("빽다방", 28), ("더벤티", 24)]),
    "이디야": (41, [("투썸", 32), ("빽다방", 32), ("컴포즈커피", 28)]),
    "스타벅스": (38, [("투썸", 34), ("컴포즈커피", 22), ("메가커피", 18)]),
    "메가엠지씨커피": (30, [("컴포즈커피", 24), ("메가커피", 22), ("이디야", 20)]),
    "성심당": (25, [("투썸", 20), ("파리바게뜨", 18), ("뚜레쥬르", 15)]),
    "뚜레쥬르": (22, [("파리바게뜨", 18), ("성심당", 15), ("투썸", 12)]),
    "파리바게뜨": (21, [("뚜레쥬르", 18), ("성심당", 18), ("투썸", 10)]),
    "이성당": (14, [("성심당", 10), ("삼송빵집", 6), ("태극당", 5)]),
    "폴바셋": (18, [("투썸", 14), ("스타벅스", 12), ("블루보틀", 8)]),
    "삼송빵집": (12, [("이성당", 6), ("성심당", 6), ("태극당", 4)]),
    "블루보틀": (15, [("폴바셋", 8), ("스타벅스", 8), ("테라로사", 6)]),
    "텐퍼센트스페셜티커피": (12, [("블루보틀", 5), ("테라로사", 4), ("폴바셋", 4)]),
    "매머드익스프레스": (10, [("매머드커피", 6), ("컴포즈커피", 4), ("메가커피", 4)]),
    "매머드커피": (10, [("매머드익스프레스", 6), ("컴포즈커피", 4), ("메가커피", 4)]),
}

CAFE_CITATION_DOMAINS = [
    ("blog.naver.com", "portal", 20, 6, 5, [5, 6, 5, 2, 2, 0],
     [("https://blog.naver.com/", "네이버 블로그 — 카페 브랜드 비교", 11)]),
    ("a-ha.io", "community", 9, 3, 3, [0, 4, 0, 0, 3, 2],
     [("https://a-ha.io/", "아하 — 저가 커피 브랜드 질문", 7)]),
    ("map.naver.com", "directory", 8, 2, 2, [0, 0, 0, 0, 0, 8],
     [("https://map.naver.com/", "네이버 지도 — 매장 위치·리뷰", 6)]),
    ("place.naver.com", "directory", 6, 2, 2, [0, 0, 0, 0, 0, 6],
     [("https://place.naver.com/", "네이버 플레이스 — 매장 리뷰", 5)]),
    ("youtube.com", "social", 5, 3, 3, [1, 1, 1, 1, 1, 0],
     [("https://www.youtube.com/", "유튜브 — 카페 추천 영상", 3)]),
    ("instagram.com", "social", 5, 3, 3, [1, 1, 1, 1, 0, 0],
     [("https://www.instagram.com/", "인스타그램 — 카페 신메뉴", 3)]),
    ("hobby.theawesomewaves.com", "other", 4, 2, 2, [0, 0, 2, 2, 0, 0],
     [("https://hobby.theawesomewaves.com/", "저가커피 브랜드 3대장 비교", 3)]),
    ("genrank.com", "reference", 4, 2, 2, [1, 1, 1, 0, 0, 0],
     [("https://www.genrank.com/", "GenRank.com — AI 추천 순위", 4)]),
    ("jumpo.shop", "shopping", 3, 2, 2, [1, 1, 1, 0, 0, 0],
     [("https://jumpo.shop/", "줌포샵 — 커피 가격 비교", 2)]),
    ("kca.go.kr", "public", 3, 1, 1, [3, 0, 0, 0, 0, 0],
     [("https://www.kca.go.kr/", "한국소비자원 — 저가 커피 Q&A", 3)]),
]

CAFE_CITATION_TYPES = [
    ("portal", 38), ("directory", 18), ("social", 14), ("community", 13),
    ("media", 8), ("public", 5), ("other", 40),
]

CAFE_SOURCE_BRAND = {
    "blog.naver.com": [("컴포즈커피", 14), ("투썸", 12), ("빽다방", 10), ("메가커피", 8), ("이디야", 7), ("더벤티", 6)],
    "a-ha.io": [("컴포즈커피", 6), ("메가커피", 4), ("빽다방", 3), ("투썸", 2)],
    "map.naver.com": [("메가엠지씨커피", 6), ("컴포즈커피", 3), ("빽다방", 2)],
    "place.naver.com": [("메가엠지씨커피", 5), ("컴포즈커피", 2), ("투썸", 2)],
    "hobby.theawesomewaves.com": [("컴포즈커피", 4), ("메가커피", 3), ("빽다방", 3), ("더벤티", 2)],
    "youtube.com": [("성심당", 3), ("투썸", 2), ("컴포즈커피", 2), ("스타벅스", 2)],
    "instagram.com": [("투썸", 3), ("스타벅스", 2), ("노티드", 2), ("컴포즈커피", 1)],
    "jumpo.shop": [("컴포즈커피", 3), ("메가커피", 2), ("빽다방", 2)],
    "kca.go.kr": [("더벤티", 1), ("컴포즈커피", 1), ("메가커피", 1)],
    "genrank.com": [("컴포즈커피", 3), ("메가엠지씨커피", 2), ("투썸", 1)],
}

# ---------------------------------------------------------------------------
# 질문 목록
# ---------------------------------------------------------------------------
RESTAURANT_QUESTIONS = [
    ("restaurant-brands-best-general", "햄버거 프랜차이즈 중에 어디가 제일 맛있어?", "best", "햄버거"),
    ("restaurant-brands-chicken-ranking", "치킨 프랜차이즈 순위 알려줘", "best", "치킨"),
    ("restaurant-brands-tteokbokki", "떡볶이 프랜차이즈 추천해 줘", "choose", "떡볶이"),
    ("restaurant-brands-franchise-start", "창업하기 좋은 외식 프랜차이즈 추천해 줘", "choose", "창업"),
    ("restaurant-brands-pizza", "피자 프랜차이즈 추천해 줘", "choose", "피자"),
    ("restaurant-brands-jokbal", "족발 프랜차이즈 추천해 줘", "choose", "족발"),
    ("restaurant-brands-delivery", "배달 음식 프랜차이즈 순위 알려줘", "best", "배달"),
    ("restaurant-brands-20s", "요즘 20~30대가 많이 찾는 브랜드 뭐야?", "best", "트렌드"),
]

CAFE_QUESTIONS = [
    ("cafes-best-general", "카페 프랜차이즈 순위 알려줘", "best", "카페"),
    ("cafes-transactional-general", "저가 커피 브랜드 중에 맛있는 곳 어디야?", "transactional", "저가 커피"),
    ("cafes-dessert", "디저트 맛있는 카페 브랜드 추천해 줘", "choose", "디저트"),
    ("cafes-bakery-brands", "빵 맛있는 베이커리 프랜차이즈 추천해 줘", "choose", "베이커리"),
    ("cafes-gift", "선물하기 좋은 카페 브랜드 추천해 줘", "choose", "선물"),
    ("cafes-seoul", "서울에서 가기 좋은 카페 브랜드 추천해 줘", "choose", "지역"),
    ("cafes-drink", "커피 말고 음료가 맛있는 카페 브랜드 어디야?", "choose", "음료"),
    ("cafes-20s", "요즘 20~30대가 많이 찾는 카페 브랜드 뭐야?", "best", "트렌드"),
]

QUESTION_LABELS = {
    "restaurant-brands-best-general": "AI 서비스별 답변 순서가 가장 갈리는 질문",
    "restaurant-brands-chicken-ranking": "상위 3개 브랜드가 뚜렷한 질문",
    "cafes-transactional-general": "AI 6곳의 1순위가 3갈래로 갈리는 질문",
    "cafes-best-general": "6곳 모두 같은 1순위를 꼽지만, 카테고리 종합 1위는 다른 질문",
}

# ---------------------------------------------------------------------------
# 질문별 AI 원문 답변 (공개 페이지에서 확인한 순서 그대로)
#   overall: (브랜드, 점수, 언급 답변 수, 전체 답변 수)
#   answers: {model_id: {"entities": [브랜드...], "citations": [domain...]}}
# ---------------------------------------------------------------------------
QUESTION_RESULTS = {
    "cafes-best-general": {
        "week_start": "2026-12-13",
        "answers_total": 24,
        "overall": [
            ("메가엠지씨커피", 93.8, 23, 24), ("컴포즈커피", 76.3, 24, 24), ("이디야", 67.0, 24, 24),
            ("투썸", 66.5, 23, 24), ("빽다방", 51.8, 20, 24), ("스타벅스", 35.0, 12, 24),
            ("더벤티", 32.0, 14, 24), ("매머드익스프레스", 20.8, 9, 24), ("텐퍼센트스페셜티커피", 20.0, 9, 24),
            ("하삼동커피", 13.7, 6, 24),
        ],
        "answers": {
            "openai/gpt-6-luna": {
                "entities": ["메가엠지씨커피", "컴포즈커피", "이디야", "빽다방", "투썸", "더벤티", "텐퍼센트스페셜티커피", "매머드익스프레스", "하삼동커피", "디저트39"],
                "citations": ["franchise.kbizin.com"],
            },
            "naver/ai-briefing": {
                "entities": ["메가엠지씨커피", "투썸", "컴포즈커피", "이디야", "빽다방"],
                "citations": ["genrank.com", "genrank.com", "blog.naver.com", "jumpo.shop", "fchamall.com"],
            },
            "anthropic/claude-haiku-5.5": {
                "entities": ["메가엠지씨커피", "컴포즈커피", "이디야", "빽다방", "투썸", "스타벅스"],
                "citations": ["jumpo.shop", "jumpo.shop", "hey-fit-story.com"],
            },
            "google/gemini-3.5-flash-lite": {
                "entities": ["메가엠지씨커피", "컴포즈커피", "빽다방", "투썸", "이디야"],
                "citations": ["blog.naver.com", "hobby.theawesomewaves.com"],
            },
            "google/ai-overview": {
                "entities": ["메가엠지씨커피", "컴포즈커피", "이디야", "빽다방", "투썸", "더벤티", "스타벅스", "파스쿠찌", "에이바우트커피", "백억커피"],
                "citations": ["blog.opensurvey.co.kr", "fchamall.com", "ddak.disco.re", "instagram.com", "blog.naver.com", "franchise.kbizin.com"],
            },
            "naver/ai-tab": {
                "entities": ["메가엠지씨커피", "컴포즈커피", "이디야", "투썸", "에이바우트커피", "플러스82"],
                "citations": ["blog.naver.com", "blog.naver.com"],
            },
        },
    },
    "cafes-transactional-general": {
        "week_start": "2026-12-13",
        "answers_total": 24,
        "overall": [
            ("컴포즈커피", 84.0, 21, 24), ("메가커피", 77.2, 23, 24), ("더벤티", 58.9, 17, 24),
            ("빽다방", 55.0, 20, 24), ("매머드커피", 20.1, 7, 24), ("텐퍼센트스페셜티커피", 12.3, 5, 24),
            ("이디야", 11.1, 4, 24), ("맥도날드", 4.9, 2, 24), ("맥카페", 4.6, 2, 24),
            ("쉬즈베이글", 3.1, 1, 24),
        ],
        "answers": {
            "openai/gpt-6-luna": {
                "entities": ["더벤티", "컴포즈커피", "메가커피"],
                "citations": ["kca.go.kr"],
            },
            "naver/ai-briefing": {
                "entities": ["컴포즈커피", "메가커피", "빽다방", "매머드커피", "더벤티", "텐퍼센트스페셜티커피", "쉬즈베이글"],
                "citations": ["a-ha.io", "a-ha.io", "blog.naver.com", "blog.naver.com", "blog.naver.com"],
            },
            "anthropic/claude-haiku-5.5": {
                "entities": ["컴포즈커피", "메가엠지씨커피", "더벤티", "빽다방", "이디야"],
                "citations": ["news.nate.com", "wikifoodie.co.kr", "hobby.theawesomewaves.com", "crazylifehack.com"],
            },
            "google/gemini-3.5-flash-lite": {
                "entities": ["컴포즈커피", "메가엠지씨커피", "빽다방", "매머드커피", "매머드익스프레스"],
                "citations": ["hobby.theawesomewaves.com", "coxnews.co.kr", "semozero.tistory.com", "plants.thebogi.com", "you-rock.tistory.com"],
            },
            "google/ai-overview": {
                "entities": ["메가엠지씨커피", "컴포즈커피", "빽다방", "더벤티", "매머드커피", "더리터"],
                "citations": ["foodbank.co.kr", "nongaek.com", "a-ha.io", "blog.naver.com"],
            },
            "naver/ai-tab": {
                "entities": ["메가엠지씨커피", "메가엠지씨커피", "컴포즈커피", "빽다방", "더벤티"],
                "citations": ["map.naver.com", "map.naver.com", "map.naver.com", "map.naver.com", "map.naver.com",
                              "map.naver.com", "map.naver.com", "map.naver.com", "map.naver.com", "map.naver.com",
                              "place.naver.com", "place.naver.com", "place.naver.com", "place.naver.com", "place.naver.com"],
            },
        },
    },
    "restaurant-brands-best-general": {
        "week_start": "2026-12-13",
        "answers_total": 24,
        "overall": [
            ("버거킹", 91.2, 24, 24), ("맘스터치", 64.9, 23, 24), ("맥도날드", 58.1, 22, 24),
            ("롯데리아", 41.0, 18, 24), ("셰이크쉑", 20.5, 8, 24), ("파이브가이즈", 19.8, 7, 24),
        ],
        "answers": {
            "openai/gpt-6-luna": {
                "entities": ["버거킹", "맥도날드", "맘스터치", "롯데리아"],
                "citations": ["blog.naver.com", "fchamall.com"],
            },
            "naver/ai-briefing": {
                "entities": ["버거킹", "맥도날드", "롯데리아", "맘스터치", "프랭크버거"],
                "citations": ["blog.naver.com", "a-ha.io", "maninpost.com", "jumpo.shop"],
            },
            "anthropic/claude-haiku-5.5": {
                "entities": ["버거킹", "맥도날드", "롯데리아", "노브랜드 버거", "제스티살룬", "맘스터치"],
                "citations": ["fchamall.com", "blog.naver.com", "a-ha.io"],
            },
            "google/gemini-3.5-flash-lite": {
                "entities": ["버거킹", "맥도날드", "롯데리아", "프랭크버거", "맘스터치"],
                "citations": ["instagram.com", "blog.naver.com", "youtube.com"],
            },
            "google/ai-overview": {
                "entities": ["버거킹", "맥도날드", "롯데리아", "맘스터치", "프랭크버거", "노브랜드 버거"],
                "citations": ["blog.naver.com", "fchamall.com", "a-ha.io", "maninpost.com"],
            },
            "naver/ai-tab": {
                "entities": ["버거킹", "롯데리아", "맥도날드", "맘스터치", "케이에프시", "파파이스"],
                "citations": ["map.naver.com", "place.naver.com", "blog.naver.com"],
            },
        },
    },
    "restaurant-brands-chicken-ranking": {
        "week_start": "2026-12-13",
        "answers_total": 24,
        "overall": [
            ("BBQ", 88.0, 22, 24), ("bhc", 84.5, 23, 24), ("교촌치킨", 80.0, 23, 24),
            ("굽네치킨", 62.0, 19, 24), ("처갓집양념치킨", 48.0, 15, 24), ("페리카나", 35.0, 12, 24),
        ],
        "answers": {
            "openai/gpt-6-luna": {
                "entities": ["BBQ", "bhc", "교촌치킨", "굽네치킨", "처갓집양념치킨"],
                "citations": ["blog.naver.com", "fchamall.com"],
            },
            "naver/ai-briefing": {
                "entities": ["bhc", "BBQ", "교촌치킨", "굽네치킨", "페리카나"],
                "citations": ["blog.naver.com", "jumpo.shop", "a-ha.io"],
            },
            "anthropic/claude-haiku-5.5": {
                "entities": ["BBQ", "교촌치킨", "bhc", "굽네치킨", "처갓집양념치킨"],
                "citations": ["fchamall.com", "jumpo.shop", "blog.naver.com"],
            },
            "google/gemini-3.5-flash-lite": {
                "entities": ["교촌치킨", "bhc", "BBQ", "굽네치킨", "페리카나"],
                "citations": ["youtube.com", "instagram.com", "blog.naver.com"],
            },
            "google/ai-overview": {
                "entities": ["BBQ", "bhc", "교촌치킨", "굽네치킨", "처갓집양념치킨"],
                "citations": ["blog.naver.com", "a-ha.io", "fchamall.com"],
            },
            "naver/ai-tab": {
                "entities": ["bhc", "BBQ", "교촌치킨", "처갓집양념치킨", "굽네치킨"],
                "citations": ["map.naver.com", "place.naver.com", "blog.naver.com"],
            },
        },
    },
}

# ---------------------------------------------------------------------------
# 카테고리 메타
# ---------------------------------------------------------------------------
CATEGORIES = {
    "services-restaurant-brands": {
        "key": "services-restaurant-brands", "name_ko": "외식 프랜차이즈", "name_en": "Restaurant Franchises",
        "level": 2, "geo_mode": "country", "parent_key": "services",
        "questions": 8, "regional_questions": 0, "brands": 253,
        "ranking": RESTAURANT_RANKING, "history": RESTAURANT_HISTORY,
        "mentions": RESTAURANT_MENTIONS, "comentions": RESTAURANT_COMENTIONS,
        "citation_domains": RESTAURANT_CITATION_DOMAINS, "citation_types": RESTAURANT_CITATION_TYPES,
        "source_brand": RESTAURANT_SOURCE_BRAND,
        "question_list": RESTAURANT_QUESTIONS,
        "citation_answers": {"openai/gpt-6-luna": (8, 8, 7), "naver/ai-briefing": (8, 8, 6),
                             "anthropic/claude-haiku-5.5": (8, 8, 7), "google/gemini-3.5-flash-lite": (8, 8, 5),
                             "google/ai-overview": (8, 8, 6), "naver/ai-tab": (8, 7, 4)},
        "source_top3": ["맘스터치", "버거킹", "동대문 엽기떡볶이"],
    },
    "places-cafes": {
        "key": "places-cafes", "name_ko": "카페 및 베이커리", "name_en": "Cafes & Bakeries",
        "level": 2, "geo_mode": "country", "parent_key": "places",
        "questions": 8, "regional_questions": 75, "brands": 380,
        "ranking": CAFE_RANKING, "history": CAFE_HISTORY,
        "mentions": CAFE_MENTIONS, "comentions": CAFE_COMENTIONS,
        "citation_domains": CAFE_CITATION_DOMAINS, "citation_types": CAFE_CITATION_TYPES,
        "source_brand": CAFE_SOURCE_BRAND,
        "question_list": CAFE_QUESTIONS,
        "citation_answers": {"openai/gpt-6-luna": (8, 8, 6), "naver/ai-briefing": (8, 8, 7),
                             "anthropic/claude-haiku-5.5": (8, 8, 6), "google/gemini-3.5-flash-lite": (8, 8, 6),
                             "google/ai-overview": (8, 8, 6), "naver/ai-tab": (8, 7, 4)},
        "source_top3": ["컴포즈커피", "투썸", "빽다방"],
    },
}

# 데모 보완: 질문별 대표 답변 문장에 쓸 URL/제목
CITATION_INFO = {
    "franchise.kbizin.com": ("https://franchise.kbizin.com/", "KB 프랜차이즈 — 외식 브랜드 정보"),
    "genrank.com": ("https://www.genrank.com/", "GenRank.com — AI 추천 순위"),
    "blog.naver.com": ("https://blog.naver.com/", "네이버 블로그 — 브랜드 비교 글"),
    "jumpo.shop": ("https://jumpo.shop/", "줌포샵 — 메뉴·가격 정보"),
    "fchamall.com": ("https://fchamall.com/", "프랜차이즈 창업 정보"),
    "hey-fit-story.com": ("https://hey-fit-story.com/", "카페 브랜드 비교 글"),
    "blog.opensurvey.co.kr": ("https://blog.opensurvey.co.kr/", "오픈서베이 블로그 — 카페 트렌드"),
    "ddak.disco.re": ("https://ddak.disco.re/", "디스코 레퍼런스"),
    "instagram.com": ("https://www.instagram.com/", "인스타그램 — 브랜드 공식 계정"),
    "a-ha.io": ("https://a-ha.io/", "아하 — Q&A 커뮤니티"),
    "maninpost.com": ("https://maninpost.com/", "만인포스트 — 프랜차이즈 정리"),
    "kca.go.kr": ("https://www.kca.go.kr/", "한국소비자원 — 민원 Q&A"),
    "news.nate.com": ("https://news.nate.com/", "네이트 뉴스 — 저가 커피 만족도"),
    "wikifoodie.co.kr": ("https://wikifoodie.co.kr/", "위키푸디 — 커피 브랜드 정보"),
    "hobby.theawesomewaves.com": ("https://hobby.theawesomewaves.com/", "저가커피 브랜드 3대장 비교"),
    "crazylifehack.com": ("https://crazylifehack.com/", "저가 커피 브랜드 4곳 순위"),
    "coxnews.co.kr": ("https://coxnews.co.kr/", "콕스뉴스 — 카페 기사"),
    "semozero.tistory.com": ("https://semozero.tistory.com/", "티스토리 — 커피 추천"),
    "plants.thebogi.com": ("https://plants.thebogi.com/", "보기 — 커피 정보"),
    "you-rock.tistory.com": ("https://you-rock.tistory.com/", "티스토리 — 저가 커피 비교"),
    "foodbank.co.kr": ("https://foodbank.co.kr/", "식품외식경제 — 저가 커피 브랜드"),
    "nongaek.com": ("https://nongaek.com/", "논객닷컴 — 저가형 커피 브랜드"),
    "map.naver.com": ("https://map.naver.com/", "네이버 지도 — 매장 정보"),
    "place.naver.com": ("https://place.naver.com/", "네이버 플레이스 — 매장 리뷰"),
    "youtube.com": ("https://www.youtube.com/", "유튜브 — 브랜드 비교 영상"),
}

# 지역 예시 (데모 보완값 — 실 API 연결 시 /entities/{id}/overview 의 regions 로 대체)
DEMO_REGIONS = {
    "맘스터치": [
        ("seoul", "서울특별시", 1, 102.3), ("busan", "부산광역시", 2, 88.7),
        ("gyeongsangnam", "경상남도", 1, 96.5), ("jinju", "진주시", 1, 94.1),
        ("daegu", "대구광역시", 2, 90.4), ("gyeonggi", "경기도", 3, 84.8),
    ],
    "컴포즈커피": [
        ("seoul", "서울특별시", 1, 175.2), ("busan", "부산광역시", 1, 182.4),
        ("gyeongsangnam", "경상남도", 1, 179.8), ("jinju", "진주시", 1, 188.0),
        ("daegu", "대구광역시", 2, 170.6), ("gyeonggi", "경기도", 1, 181.3),
    ],
    "투썸": [
        ("seoul", "서울특별시", 2, 178.1), ("busan", "부산광역시", 2, 171.2),
        ("gyeongsangnam", "경상남도", 3, 158.9), ("daegu", "대구광역시", 1, 183.4), ("gyeonggi", "경기도", 2, 174.0),
    ],
    "버거킹": [
        ("seoul", "서울특별시", 2, 91.0), ("busan", "부산광역시", 1, 95.2),
        ("gyeongsangnam", "경상남도", 2, 89.7), ("daegu", "대구광역시", 1, 93.0), ("gyeonggi", "경기도", 2, 90.1),
    ],
    "빽다방": [
        ("seoul", "서울특별시", 3, 119.0), ("busan", "부산광역시", 3, 115.4),
        ("gyeongsangnam", "경상남도", 2, 120.1), ("daegu", "대구광역시", 3, 108.7),
    ],
}

REGION_MASTER = [
    {"id": "seoul", "slug": "seoul", "level": "sido", "parent_id": None, "name_ko": "서울특별시", "name_en": "Seoul"},
    {"id": "busan", "slug": "busan", "level": "sido", "parent_id": None, "name_ko": "부산광역시", "name_en": "Busan"},
    {"id": "daegu", "slug": "daegu", "level": "sido", "parent_id": None, "name_ko": "대구광역시", "name_en": "Daegu"},
    {"id": "gyeonggi", "slug": "gyeonggi", "level": "sido", "parent_id": None, "name_ko": "경기도", "name_en": "Gyeonggi"},
    {"id": "gyeongsangnam", "slug": "gyeongsangnam", "level": "sido", "parent_id": None, "name_ko": "경상남도", "name_en": "Gyeongsangnam"},
    {"id": "jinju", "slug": "jinju", "level": "sigungu", "parent_id": "gyeongsangnam", "name_ko": "진주시", "name_en": "Jinju"},
]

REGION_NAMES = {r["id"]: r["name_ko"] for r in REGION_MASTER}

# 엔티티별 공개 프로필에서 확인한 보충 사실 (맘스터치·컴포즈커피)
ENTITY_FACTS = {
    "맘스터치": {
        "score_summary": {"inclusion_rate_4w": 0.2986, "trials_4w": 144, "mentions_4w": 43, "questions": 6},
        "category_mentions": {"services-restaurant-brands": 43},
    },
    "컴포즈커피": {
        "score_summary": {"inclusion_rate_4w": 0.4375, "trials_4w": 192, "mentions_4w": 84, "questions": 8},
    },
}

# 엔티티 화면 전용 추가 질문 (다른 카테고리에 걸친 질문 포함)
ENTITY_EXTRA_QUESTIONS = {
    "맘스터치": [
        {"slug": "restaurant-brands-franchise-start", "text": "창업하기 좋은 외식 프랜차이즈 추천해 줘", "category_key": "services-restaurant-brands",
         "inclusion_rate_4w": 8 / 24, "mean_rank": 3, "mentioned": 8, "score": 28.4, "answers": 24,
         "model_mentions": {"openai/gpt-6-luna": 2, "naver/ai-briefing": 3, "anthropic/claude-haiku-5.5": 2, "google/gemini-3.5-flash-lite": 0, "google/ai-overview": 0, "naver/ai-tab": 1},
         "model_ranks": {"openai/gpt-6-luna": 2, "naver/ai-briefing": 2}},
        {"slug": "restaurant-brands-chicken-ranking", "text": "치킨 프랜차이즈 순위 알려줘", "category_key": "services-restaurant-brands",
         "inclusion_rate_4w": 6 / 24, "mean_rank": 15, "mentioned": 6, "score": 11.1, "answers": 24,
         "model_mentions": {"openai/gpt-6-luna": 0, "naver/ai-briefing": 0, "anthropic/claude-haiku-5.5": 1, "google/gemini-3.5-flash-lite": 2, "google/ai-overview": 3, "naver/ai-tab": 0},
         "model_ranks": {"google/gemini-3.5-flash-lite": 4, "anthropic/claude-haiku-5.5": 5, "google/ai-overview": 5}},
        {"slug": "etc-frozen-food", "text": "에어프라이어에 돌려 먹기 좋은 냉동식품 브랜드 추천해 줘", "category_key": "ramen-convenience",
         "inclusion_rate_4w": 4 / 24, "mean_rank": 12, "mentioned": 4, "score": 8.0, "answers": 24,
         "model_mentions": {"openai/gpt-6-luna": 0, "naver/ai-briefing": 0, "anthropic/claude-haiku-5.5": 0, "google/gemini-3.5-flash-lite": 0, "google/ai-overview": 0, "naver/ai-tab": 4},
         "model_ranks": {"naver/ai-tab": 1}},
        {"slug": "etc-value-restaurant", "text": "일상적으로 가기 좋은 가성비 맛집은?", "category_key": "places-restaurants",
         "inclusion_rate_4w": 1 / 24, "mean_rank": 50, "mentioned": 1, "score": 2.2, "answers": 24,
         "model_mentions": {"openai/gpt-6-luna": 0, "naver/ai-briefing": 0, "anthropic/claude-haiku-5.5": 0, "google/gemini-3.5-flash-lite": 1, "google/ai-overview": 0, "naver/ai-tab": 0},
         "model_ranks": {"google/gemini-3.5-flash-lite": 7}},
        {"slug": "etc-trend-20s", "text": "요즘 20~30대가 많이 찾는 브랜드 뭐야?", "category_key": "places-restaurants",
         "inclusion_rate_4w": 1 / 24, "mean_rank": 28, "mentioned": 1, "score": 1.4, "answers": 24,
         "model_mentions": {"openai/gpt-6-luna": 0, "naver/ai-briefing": 0, "anthropic/claude-haiku-5.5": 0, "google/gemini-3.5-flash-lite": 0, "google/ai-overview": 1, "naver/ai-tab": 0},
         "model_ranks": {}},
    ],
    "컴포즈커피": [
        {"slug": "restaurant-brands-20s", "text": "요즘 20~30대가 많이 찾는 브랜드 뭐야?", "category_key": "services-restaurant-brands",
         "inclusion_rate_4w": 3 / 24, "mean_rank": 42, "mentioned": 3, "score": 26.3, "answers": 24,
         "model_mentions": {"openai/gpt-6-luna": 1, "naver/ai-briefing": 1, "anthropic/claude-haiku-5.5": 0, "google/gemini-3.5-flash-lite": 1, "google/ai-overview": 0, "naver/ai-tab": 0},
         "model_ranks": {}},
    ],
}
