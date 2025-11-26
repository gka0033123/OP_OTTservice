import streamlit as st
from dotenv import load_dotenv
import os
import requests
import datetime
from dateutil.relativedelta import relativedelta
import google.generativeai as genai
import json

# -----------------------------
# 초기 설정
# -----------------------------
load_dotenv()

TMDB_KEY = os.getenv("TMDB_API_KEY")
YOUTUBE_KEY = os.getenv("YOUTUBE_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

# Gemini 설정
genai.configure(api_key=GEMINI_KEY)

st.set_page_config(page_title="영화 추천 & OTT 구독 캘린더", layout="wide")
st.title("🎬 영화 추천 & 📅 OTT 구독 관리 서비스")

# 세션 상태 초기화 (기존 유지 + AI 추천 결과 추가)
if "selected_movie_id" not in st.session_state:
    st.session_state.selected_movie_id = None
if "search_results" not in st.session_state:
    st.session_state.search_results = []
if "subscriptions" not in st.session_state:
    st.session_state.subscriptions = []
if "ai_recommendations" not in st.session_state:
    st.session_state.ai_recommendations = []


# -----------------------------
# TMDB API 함수 (기존 유지)
# -----------------------------
def search_movie(query):
    url = "https://api.themoviedb.org/3/search/movie"
    params = {"api_key": TMDB_KEY, "query": query, "language": "ko-KR"}
    response = requests.get(url, params=params)
    return response.json() if response.status_code == 200 else {"results": []}

def get_movie_detail(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}"
    params = {"api_key": TMDB_KEY, "language": "ko-KR"}
    return requests.get(url, params=params).json()

def get_similar_movies(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/similar"
    params = {"api_key": TMDB_KEY, "language": "ko-KR"}
    return requests.get(url, params=params).json()

def get_watch_providers(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/watch/providers"
    params = {"api_key": TMDB_KEY}
    return requests.get(url, params=params).json()


# -----------------------------
# YouTube API 함수 (기존 유지)
# -----------------------------
def youtube_search(query, max_results=5):
    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "key": YOUTUBE_KEY,
        "q": query,
        "part": "snippet",
        "type": "video",
        "maxResults": max_results,
        "regionCode": "KR"
    }
    response = requests.get(url, params=params)
    return response.json() if response.status_code == 200 else {}


# -----------------------------
# [NEW] Gemini AI 추천 함수
# -----------------------------
def get_ai_movie_recommendations(user_input):
    model = genai.GenerativeModel('gemini-2.5-flash')
    
    # 프롬프트 엔지니어링: JSON 형식으로 명확한 출력을 요구
    prompt = f"""
    당신은 영화 전문 큐레이터입니다. 사용자가 다음과 같은 취향이나 상황을 설명했습니다:
    "{user_input}"
    
    이 요청에 가장 잘 어울리는 영화 3~4편을 추천해주세요.
    반드시 다음 JSON 형식(list of objects)으로만 응답하세요. 마크다운이나 다른 텍스트는 포함하지 마세요.
    검색 정확도를 위해 'title'은 원제(영어) 혹은 TMDB에서 검색되기 쉬운 공식 한국어 제목을 사용하세요.
    
    [
        {{
            "title": "영화 제목",
            "reason": "추천하는 이유 (한국어로 1~2문장)"
        }},
        ...
    ]
    """
    
    try:
        response = model.generate_content(prompt)
        # 응답 텍스트에서 JSON 부분만 추출 (가끔 ```json ``` 태그가 붙을 수 있음)
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        st.error(f"AI 추천 중 오류가 발생했습니다: {e}")
        return []


# =============================
#           탭 구성
# =============================
# 탭을 3개로 확장
tab1, tab2, tab3 = st.tabs(["🎬 영화 검색", "📅 OTT 구독 달력", "🤖 AI 맞춤 추천"])


# ============================================================
#                     🎬 TAB 1 — 영화 검색
# ============================================================
with tab1:
    st.header("🎬 영화 검색 서비스")
    movie_name = st.text_input("영화 제목을 입력하세요", key="tab1_search")

    if st.button("검색하기", key="tab1_btn"):
        if movie_name:
            search_data = search_movie(movie_name)
            if search_data.get("results"):
                st.session_state.search_results = search_data["results"][:12]
                st.session_state.selected_movie_id = None # 검색 시 상세 정보 초기화
                st.rerun()
            else:
                st.error("검색 결과가 없습니다.")

    # 1. 상세 정보가 선택되지 않은 경우 (selected_movie_id가 None) -> 검색 결과 리스트 표시
    if st.session_state.search_results and st.session_state.selected_movie_id is None:
        st.subheader("🔍 검색 결과")
        cols = st.columns(4)
        for idx, movie in enumerate(st.session_state.search_results):
            # ... (기존 포스터 리스트 표시 로직) ...
            with cols[idx % 4]:
                poster = movie.get("poster_path")
                title = movie.get("title")
                year = movie.get("release_date", "")[:4]
                if poster:
                    st.image("https://image.tmdb.org/t/p/w500" + poster, width=150)
                st.caption(f"{title} ({year})")
                if st.button("선택", key=f"select_{movie['id']}"):
                    st.session_state.selected_movie_id = movie["id"]
                    st.session_state.search_results = []
                    st.rerun()


    # 2. 상세 정보가 선택된 경우 (selected_movie_id가 설정된 경우) -> 상세 정보 표시 (★이 부분이 핵심★)
    if st.session_state.selected_movie_id:
        movie_id = st.session_state.selected_movie_id

        # 돌아가기 버튼
        if st.button("⬅️ 검색 결과로 돌아가기", key="back_from_detail"):
            st.session_state.selected_movie_id = None
            st.session_state.search_results = [] # 상세 보기 후 돌아가면 검색 리스트도 초기화
            st.rerun()

        detail = get_movie_detail(movie_id)

        if detail.get("title"):
            st.header(detail.get("title"))

            # 포스터 및 기본 정보
            col1, col2 = st.columns([1, 2])
            with col1:
                poster_path = detail.get("poster_path")
                if poster_path:
                    st.image("https://image.tmdb.org/t/p/w500" + poster_path, use_column_width=True)

            with col2:
                st.subheader("기본 정보")
                st.write(f"**원제:** {detail.get('original_title', 'N/A')}")
                st.write(f"**개봉일:** {detail.get('release_date', 'N/A')}")
                st.write(f"**평점:** ⭐ {detail.get('vote_average'):.1f} / 10")
                st.write(f"**장르:** {', '.join([g['name'] for g in detail.get('genres', [])])}")

            st.markdown("### 📜 줄거리")
            st.write(detail.get('overview', '줄거리 정보가 없습니다.'))

            # -----------------------------
        # OTT 제공처
        # -----------------------------
        st.markdown("---")
        st.subheader("📺 시청 가능한 OTT")

        providers = get_watch_providers(movie_id)

        if "results" in providers and "KR" in providers["results"]:
            kr = providers["results"]["KR"]
            ott_link = kr.get("link")
            flatrate = kr.get("flatrate", [])

            if flatrate:
                cols = st.columns(5)

                for idx, ott in enumerate(flatrate):
                    with cols[idx % 5]:
                        logo = ott.get("logo_path")
                        name = ott.get("provider_name")

                        if logo:
                            logo_url = "https://image.tmdb.org/t/p/w200" + logo
                            st.markdown(
                                f"""
                                <a href="{ott_link}" target="_blank">
                                    <img src="{logo_url}" width="60"/>
                                </a>
                                """,
                                unsafe_allow_html=True
                            )
                        st.caption(name)
            else:
                st.write("한국에서 이용 가능한 OTT 정보가 없습니다.")
        else:
            st.write("OTT 정보가 없습니다.")

        # -----------------------------
        # YouTube 추천 영상
        # -----------------------------
        st.markdown("---")
        st.subheader("📺 YouTube 추천 영상")

        search_terms = [
            f"{detail['title']} review",
            f"{detail['title']} analysis",
            f"{detail['title']} ost",
            f"{detail['title']} trailer",
        ]

        videos = []
        for term in search_terms:
            result = youtube_search(term, max_results=3)
            if "items" in result:
                videos.extend(result["items"])

        seen = set()
        unique_videos = []
        for v in videos:
            vid = v["id"]["videoId"]
            if vid not in seen:
                unique_videos.append(v)
                seen.add(vid)

        video_cols = st.columns(3)

        for idx, v in enumerate(unique_videos[:12]):
            snippet = v["snippet"]
            video_id = v["id"]["videoId"]
            with video_cols[idx % 3]:
                st.image(snippet["thumbnails"]["medium"]["url"])
                st.markdown(f"**{snippet['title']}**")
                st.caption(f"채널: {snippet['channelTitle']}")
                st.markdown(f"[YouTube에서 보기](https://www.youtube.com/watch?v={video_id})")


# ============================================================
#              📅 TAB 2 — OTT 구독 달력 (기존 코드)
# ============================================================
# (OTT_PLANS 데이터 등 기존 코드 유지)
# ...
OTT_PLANS = {
    "Netflix": {"월간: Basic": 9900, "월간: Standard": 14500, "월간: Premium": 18500},
    "Disney+": {"월간: Standard": 9900, "연간: Yearly": 99000},
    "Wavve": {"월간: 베이직": 7900, "월간: 프리미엄": 11900},
    "TVING": {"월간: 기본": 10800},
    "Prime Video": {"월간: 월정액": 5500},
    "Apple TV+": {"월간: Standard": 6500},
    "기타": {"월간: 기본": 0}
}

with tab2:
    st.header("📅 나의 OTT 구독 달력")
    # ... (기존 Tab 2 코드 내용 그대로 유지) ...
    with st.form("subscription_form", clear_on_submit=True):
        name = st.selectbox("서비스 이름", list(OTT_PLANS.keys()))
        plan_options = list(OTT_PLANS[name].keys())
        plan = st.selectbox("요금제 선택", plan_options)
        price = OTT_PLANS[name][plan]
        start_date = st.date_input("최근 결제일")
        cycle = st.radio("결제 주기", ["월간", "연간"], horizontal=True)
        submitted = st.form_submit_button("추가하기")

        if submitted:
            if cycle == "월간":
                next_payment = start_date + relativedelta(months=1)
            else:
                next_payment = start_date + relativedelta(years=1)
            st.session_state.subscriptions.append({
                "name": name, "plan": plan, "price": price,
                "start_date": start_date, "cycle": cycle, "next_payment": next_payment
            })
            st.success(f"{name} 추가 완료!")

    st.subheader("📌 내 구독 목록")
    if not st.session_state.subscriptions:
        st.info("구독 정보가 없습니다.")
    else:
        for sub in st.session_state.subscriptions:
            days_left = (sub["next_payment"] - datetime.date.today()).days
            st.success(f"{sub['name']} ({sub['plan']}) - D-{days_left}일 ({sub['next_payment']})")


# ============================================================
#                  🤖 TAB 3 — AI 맞춤 추천 (NEW)
# ============================================================
with tab3:
    st.header("🤖 AI 영화 큐레이터")
    st.write("원하는 분위기, 배우, 소재 등을 자유롭게 적어주세요. Gemini가 딱 맞는 영화를 찾아줍니다!")
    
    # 예시 힌트 제공
    st.info("💡 예시: '반전이 있는 스릴러 영화 추천해줘', '비오는 날 보기 좋은 우울한 로맨스 영화', '아이언맨처럼 기술이 많이 나오는 영화'")

    user_query = st.text_area("어떤 영화를 찾고 계신가요?", height=100)
    
    if st.button("AI에게 추천받기 ✨"):
        if user_query:
            with st.spinner("Gemini가 영화를 고르고 있습니다... 🤔"):
                # 1. Gemini에게 추천 영화 리스트 받기
                recommendations = get_ai_movie_recommendations(user_query)
                st.session_state.ai_recommendations = recommendations
        else:
            st.warning("내용을 입력해주세요!")

    # 추천 결과가 있으면 표시
    if st.session_state.ai_recommendations:
        st.subheader("🎬 Gemini의 추천 리스트")
        
        for rec in st.session_state.ai_recommendations:
            rec_title = rec.get("title")
            rec_reason = rec.get("reason")
            
            # 2. 추천받은 제목으로 TMDB 검색 수행
            tmdb_result = search_movie(rec_title)
            
            with st.container():
                col_img, col_info = st.columns([1, 3])
                
                # 검색 결과가 있는 경우 가장 첫 번째(정확도 높은) 영화 정보를 가져옴
                if tmdb_result["results"]:
                    best_match = tmdb_result["results"][0]
                    poster_path = best_match.get("poster_path")
                    release_date = best_match.get("release_date", "정보 없음")
                    
                    with col_img:
                        if poster_path:
                            st.image("https://image.tmdb.org/t/p/w500" + poster_path, width=120)
                        else:
                            st.write("🖼 이미지 없음")
                    
                    with col_info:
                        st.markdown(f"### {best_match['title']} ({release_date[:4]})")
                        st.info(f"🗣 **AI 추천 사유:** {rec_reason}")
                        st.write(f"⭐ 평점: {best_match.get('vote_average')}")
                        
                        # 상세 보기 버튼 (Tab 1의 로직을 재사용하여 상세 정보 표시 가능)
                        if st.button("이 영화 자세히 보기", key=f"ai_btn_{best_match['id']}"):
                            # 1. 선택된 영화 ID 저장
                            st.session_state.selected_movie_id = best_match["id"]
                            # 2. 혹시 남아있을 수 있는 검색 결과 초기화 (Tab 1이 바로 상세를 띄우도록)
                            st.session_state.search_results = []
                            # 3. Streamlit에게 스크립트를 처음부터 다시 실행하라고 명령
                            st.rerun() # <-- 이 부분이 핵심입니다!
                else:
                    # TMDB에서 검색되지 않은 경우 텍스트로만 표시
                    with col_info:
                        st.markdown(f"### {rec_title}")
                        st.write(f"🗣 **AI 추천 사유:** {rec_reason}")
                        st.caption("⚠️ TMDB에서 상세 정보를 찾을 수 없습니다.")
                
                st.divider()