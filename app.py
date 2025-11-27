import streamlit as st
from dotenv import load_dotenv
import os
import requests
import datetime
from dateutil.relativedelta import relativedelta
import google.generativeai as genai
import json

# -----------------------------
# 초기 설정 및 API 키 로드
# -----------------------------
load_dotenv()

TMDB_KEY = os.getenv("TMDB_API_KEY")
YOUTUBE_KEY = os.getenv("YOUTUBE_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

# Gemini 설정
genai.configure(api_key=GEMINI_KEY)
# -----------------------------
# [NEW] Gemini 모델 단일 인스턴스 초기화 (캐싱)
# -----------------------------
@st.cache_resource
def get_gemini_model():
    """System Instruction을 적용한 Gemini 모델을 단 한 번만 초기화하고 캐시합니다."""
    system_instruction =(
        "당신은 영화 전문 큐레이터입니다. 사용자 요청에 따라 가장 적절하고 흥미로운 영화를 선별하고 추천해야 합니다."
        "답변은 반드시 한국어로 하며, 응답은 오직 지정된 JSON 형식으로만 출력해야 합니다."
        "출력 외의 다른 설명이나 문구는 절대 포함하지 마세요."
        )
    
    return genai.GenerativeModel(
        'gemini-2.5-flash',
        system_instruction=system_instruction
    )

# 캐시된 모델을 미리 가져와 변수에 저장
GEMINI_MODEL = get_gemini_model()

st.set_page_config(page_title="영화 추천 & OTT 구독 캘린더", layout="wide")
st.title("🎬 영화 추천 & 📅 OTT 구독 관리 서비스")

# 세션 상태 초기화
if "selected_movie_id" not in st.session_state:
    st.session_state.selected_movie_id = None
if "search_results" not in st.session_state:
    st.session_state.search_results = []
if "subscriptions" not in st.session_state:
    st.session_state.subscriptions = []
if "ai_recommendations" not in st.session_state:
    st.session_state.ai_recommendations = []
# [NEW] 최근 본 영화 기록 초기화 (ID, 제목, 포스터 경로 저장)
if "watched_movies_history" not in st.session_state:
    st.session_state.watched_movies_history = []


# -----------------------------
# OTT 요금제 데이터 (Tab 2용)
# -----------------------------
OTT_PLANS = {
    "Netflix": {"월간: Basic": 9900, "월간: Standard": 14500, "월간: Premium": 18500},
    "Disney+": {"월간: Standard": 9900, "연간: Yearly": 99000},
    "Wavve": {"월간: 베이직": 7900, "월간: 프리미엄": 11900},
    "TVING": {"월간: 기본": 10800},
    "Prime Video": {"월간: 월정액": 5500},
    "Apple TV+": {"월간: Standard": 6500},
    "기타": {"월간: 기본": 0}
}


# -----------------------------
# TMDB / YouTube API 함수 (기존 유지)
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

def get_watch_providers(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/watch/providers"
    params = {"api_key": TMDB_KEY}
    return requests.get(url, params=params).json()

def add_to_watched_history(movie_id, title, poster_path):
    """선택된 영화 정보를 기록에 추가합니다."""
    
    history = st.session_state.watched_movies_history
    new_entry = {'id': movie_id, 'title': title, 'poster_path': poster_path}
    
    # 중복 제거 (ID 기반)
    # 이미 있는 경우 해당 항목을 리스트에서 제거합니다.
    history = [item for item in history if item['id'] != movie_id]
    
    # 새 영화를 맨 앞에 추가
    history.insert(0, new_entry)
    
    # 최대 5개까지만 유지
    st.session_state.watched_movies_history = history[:5]

# -----------------------------
# TMDB / YouTube API 함수 (기존 유지)
# -----------------------------
# ... (기존 search_movie, get_movie_detail, get_watch_providers 함수 유지) ...

def get_similar_movies(movie_id):
    """TMDB API를 사용하여 특정 영화와 유사한 영화 목록을 가져옵니다."""
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/similar"
    params = {"api_key": TMDB_KEY, "language": "ko-KR"}
    response = requests.get(url, params=params)
    return response.json() if response.status_code == 200 else {"results": []}

# ... (기존 youtube_search, get_ai_movie_recommendations 함수 유지) ...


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


# app.py 파일 내 get_ai_movie_recommendations 함수 전체를 이 코드로 대체합니다.

def get_ai_movie_recommendations(user_input, watched_history):
    
    model = GEMINI_MODEL # 캐시된 모델 인스턴스를 사용
    
    # 최근 본 영화 기록을 프롬프트에 포함하기 위해 텍스트로 가공
    history_titles = [item['title'] for item in watched_history]
    if history_titles:
        history_str = "\n".join(f"- {title}" for title in history_titles)
    else:
        history_str = "없음"

    # 프롬프트: 역할 문구 제거, 동적 데이터와 조건만 전달
    prompt = f"""
    [입력 정보]
    사용자의 최근 본 영화 기록 (참고용):
    ---
    {history_str}
    ---

    사용자가 현재 원하는 영화에 대한 설명:
    "{user_input}"
    
    [추천 원칙]
    1. 만약 최근 본 영화 기록이 현재 요청과 **장르, 분위기, 배우 등**이 유사하여 관련이 있다고 **스스로 판단**한다면, 기록을 참고하여 추천의 폭을 넓히세요.
    2. 만약 기록이 요청과 **전혀 무관하다고 판단되면**, 기록은 무시하고 오직 현재 요청에만 집중하여 추천하세요.
    3. 총 3~4편의 영화를 추천해주세요.
    
    [출력 형식]
    반드시 다음 JSON 형식(list of objects)으로만 응답하세요.
    검색 정확도를 위해 'title'은 원제(영어) 혹은 TMDB에서 검색되기 쉬운 공식 한국어 제목을 사용하세요.
    
    [
        {{
            "title": "영화 제목",
            "reason": "추천하는 이유 (한국어로 1~2문장). (기록을 참고했다면 그 사실을 간접적으로 언급할 수 있습니다.)"
        }},
        ...
    ]
    """
    
    try:
        response = model.generate_content(prompt)
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        st.error(f"AI 추천 중 오류가 발생했습니다: {e}. AI의 응답 형식을 확인해주세요.")
        return []

# -----------------------------
# ★NEW: 상세 정보 표시 로직 함수 (글로벌 영역)
# -----------------------------
def display_movie_details(movie_id):
    # 돌아가기 버튼을 최상단에 배치
    if st.button("⬅️ 검색/추천 화면으로 돌아가기", key="back_from_detail_global"):
        st.session_state.selected_movie_id = None
        st.session_state.search_results = []
        st.session_state.ai_recommendations = []
        st.rerun()

    detail = get_movie_detail(movie_id)

    if detail.get("title"):
        st.header(detail.get("title"))

        # 포스터 및 기본 정보
        col1, col2 = st.columns([1, 2])
        with col1:
            poster_path = detail.get("poster_path")
            if poster_path:
                st.image("https://image.tmdb.org/t/p/w500" + poster_path, use_container_width=True)

        with col2:
            st.subheader("기본 정보")
            st.write(f"**원제:** {detail.get('original_title', 'N/A')}")
            st.write(f"**개봉일:** {detail.get('release_date', 'N/A')}")
            st.write(f"**평점:** ⭐ {detail.get('vote_average', 0.0):.1f} / 10")
            st.write(f"**장르:** {', '.join([g['name'] for g in detail.get('genres', [])])}")

        st.markdown("### 📜 줄거리")
        st.write(detail.get('overview', '줄거리 정보가 없습니다.'))

        # OTT 정보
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
        
        # --- [새로운 기능] 유사 영화 추천 섹션 ---
        st.markdown("---")
        st.markdown("### 🎬 이 영화와 유사한 추천 작품")
        
        similar_movies_data = get_similar_movies(movie_id)
        similar_results = similar_movies_data.get("results", [])
        
        if similar_results:
            # 최대 8개까지만 보여줍니다.
            cols = st.columns(4) 
            for idx, movie in enumerate(similar_results[:8]):
                with cols[idx % 4]:
                    poster = movie.get("poster_path")
                    title = movie.get("title")
                    year = movie.get("release_date", "")[:4]
                    
                    if poster:
                        st.image("https://image.tmdb.org/t/p/w500" + poster, width=150)
                        
                    # 클릭 시 해당 영화의 상세 정보로 이동
                    if st.button(f"{title} ({year})", key=f"similar_{movie['id']}"):
                        st.session_state.selected_movie_id = movie["id"]
                        st.rerun()
        else:
            st.info("유사한 추천 영화를 찾지 못했습니다.")
        st.markdown("---")
        # ---------------------------------------------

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
                st.video(f"https://www.youtube.com/watch?v={video_id}")


# ============================================================
#                      메인 애플리케이션 흐름
# ============================================================

# ★ 핵심 수정 사항: selected_movie_id가 있으면 탭을 무시하고 상세 정보를 표시합니다.
if st.session_state.selected_movie_id:
    display_movie_details(st.session_state.selected_movie_id)
    # 선택된 영화가 있으면 여기서 렌더링이 종료되어 탭이 보이지 않습니다.
else:
    # 선택된 영화가 없으면 기존처럼 탭을 표시합니다.
    tab1, tab2, tab3 = st.tabs(["🎬 영화 검색", "📅 OTT 구독 달력", "🤖 AI 맞춤 추천"])

    # ============================================================
    #                     🎬 TAB 1 — 영화 검색
    # ============================================================
    # app.py 파일 내 with tab1: 섹션 수정

    # app.py 파일 내 with tab1: 섹션 수정

    with tab1:
        st.header("🎬 영화 검색 서비스")
        
        movie_name = st.text_input("영화 제목을 입력하세요", key="tab1_search")

        if st.button("검색하기", key="tab1_btn"):
            if movie_name:
                search_data = search_movie(movie_name)
                if search_data.get("results"):
                    st.session_state.search_results = search_data["results"][:12]
                    st.session_state.selected_movie_id = None
                    st.rerun()
                else:
                    st.error("검색 결과가 없습니다.")
            else:
                st.warning("검색어를 입력해주세요.")


        # --- [NEW] 최근 본 영화 기록 표시 섹션 ---
        if st.session_state.watched_movies_history:
            st.markdown("##### 🍿 최근 본 영화")
            
            # 영화 기록을 가로로 표시 (최대 5개)
            history_cols = st.columns(len(st.session_state.watched_movies_history))
            
            for idx, item in enumerate(st.session_state.watched_movies_history):
                with history_cols[idx]:
                    title = item['title']
                    poster_path = item['poster_path']
                    
                    # 포스터와 제목 표시
                    if poster_path:
                        # 포스터를 클릭하면 버튼이 작동하도록 st.image 바로 아래에 버튼을 둡니다.
                        st.image("https://image.tmdb.org/t/p/w500" + poster_path, width=150)
                    else:
                        st.caption("🖼 이미지 없음")
                        
                    # 클릭하면 상세 정보로 이동하는 버튼/로직
                    if st.button(title, key=f"watched_btn_{item['id']}"):
                        st.session_state.selected_movie_id = item["id"]
                        st.session_state.search_results = []
                        
                        # 기록을 다시 맨 앞으로 당김 (방금 본 영화)
                        add_to_watched_history(item['id'], item['title'], item['poster_path']) 
                        
                        st.rerun()
        st.markdown("---") # 기록 섹션과 검색 결과 리스트 분리


        # 1. 상세 정보가 선택되지 않은 경우 -> 검색 결과 리스트 표시
        if st.session_state.search_results:
            st.subheader("🔍 검색 결과")
            cols = st.columns(4)
            for idx, movie in enumerate(st.session_state.search_results):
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
                        
                        # [NEW] 선택 시 기록 저장
                        add_to_watched_history(movie["id"], movie["title"], movie["poster_path"]) 
                        
                        st.rerun()


    # ============================================================
    #              📅 TAB 2 — OTT 구독 달력 (기존 코드 유지)
    # ============================================================
    with tab2:
        st.header("📅 나의 OTT 구독 달력")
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
    #                  🤖 TAB 3 — AI 맞춤 추천
    # ============================================================
    with tab3:
        st.header("🤖 AI 영화 큐레이터")
        st.write("원하는 분위기, 배우, 소재 등을 자유롭게 적어주세요. Gemini가 딱 맞는 영화를 찾아줍니다!")
        st.info("💡 예시: '반전이 있는 스릴러 영화 추천해줘', '비오는 날 보기 좋은 우울한 로맨스 영화'")

        user_query = st.text_area("어떤 영화를 찾고 계신가요?", height=100)
        
        if st.button("AI에게 추천받기 ✨", key="ai_recommend_btn"):
            if user_query:
                with st.spinner("Gemini가 영화를 고르고 있습니다... 🤔"):
                    # [NEW] 현재 최근 본 영화 기록을 가져옵니다.
                    current_history = st.session_state.watched_movies_history
                    
                    # [NEW] 기록을 포함하여 AI 추천 함수를 호출합니다.
                    recommendations = get_ai_movie_recommendations(user_query, current_history)
                    st.session_state.ai_recommendations = recommendations
            else:
                st.warning("내용을 입력해주세요!")

        if st.session_state.ai_recommendations:
            st.subheader("🎬 Gemini의 추천 리스트")
            
            for rec in st.session_state.ai_recommendations:
                rec_title = rec.get("title")
                rec_reason = rec.get("reason")
                
                tmdb_result = search_movie(rec_title)
                
                with st.container():
                    col_img, col_info = st.columns([1, 3])
                    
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
                            st.write(f"⭐ 평점: {best_match.get('vote_average'):.1f}")
                            
                            # ★ 핵심 수정: 버튼 클릭 시 ID를 설정하고 바로 재실행
                            if st.button("이 영화 자세히 보기", key=f"ai_btn_{best_match['id']}"):
                                st.session_state.selected_movie_id = best_match["id"]
                                st.session_state.search_results = []
                                add_to_watched_history(best_match["id"], best_match["title"], best_match["poster_path"])
                                st.rerun() # <-- 재실행하여 상단 global check 로직을 타도록 함

                    else:
                        with col_info:
                            st.markdown(f"### {rec_title}")
                            st.write(f"🗣 **AI 추천 사유:** {rec_reason}")
                            st.caption("⚠️ TMDB에서 상세 정보를 찾을 수 없습니다.")
                    
                    st.divider()