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


def get_ai_movie_recommendations(user_input):
    model = genai.GenerativeModel('gemini-2.5-flash')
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
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        st.error(f"AI 추천 중 오류가 발생했습니다: {e}")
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
                st.image("https://image.tmdb.org/t/p/w500" + poster_path, use_column_width=True)

        with col2:
            st.subheader("기본 정보")
            st.write(f"**원제:** {detail.get('original_title', 'N/A')}")
            st.write(f"**개봉일:** {detail.get('release_date', 'N/A')}")
            st.write(f"**평점:** ⭐ {detail.get('vote_average', 0.0):.1f} / 10")
            st.write(f"**장르:** {', '.join([g['name'] for g in detail.get('genres', [])])}")

        st.markdown("### 📜 줄거리")
        st.write(detail.get('overview', '줄거리 정보가 없습니다.'))

        # OTT 정보
        st.markdown("### 🌐 OTT 시청 가능 플랫폼")
        st.caption("아이콘 클릭 시 해당 OTT의 시청 페이지로 이동합니다.") # 안내 문구 추가

        providers_data = get_watch_providers(movie_id)
        
        ott_base_link = None
        if 'KR' in providers_data['results']:
            if 'link' in providers_data['results']['KR']:
                 ott_base_link = providers_data['results']['KR']['link']

            providers = providers_data['results']['KR']

        

        if 'flatrate' in providers:
            cols = st.columns(6)
                
            for i, provider in enumerate(providers['flatrate']):
                with cols[i % 6]:
                    logo_path = provider['logo_path']
                    provider_name = provider['provider_name']
                        
                    # OTT 로고 URL 생성
                    logo_url = f"https://image.tmdb.org/t/p/w500{logo_path}"
                        
                    # 마크다운을 사용하여 이미지에 하이퍼링크 적용
                    # 현재는 모든 OTT 아이콘을 공통의 'ott_base_link' (TMDB 통합 링크)로 연결
                    # 개별 OTT의 직접적인 영화 페이지 URL은 TMDB가 제공하지 않으므로, 
                    # 최선책인 TMDB의 해당 영화 OTT 정보 페이지로 연결합니다.
                    if ott_base_link:
                        markdown_link = f"[![{provider_name}]({logo_url})](/{ott_base_link})"
                    else:
                        # 링크 정보가 없을 경우 이미지 캡션만 표시
                        markdown_link = f"![{provider_name}]({logo_url})"

                    st.markdown(markdown_link, unsafe_allow_html=True)
                    st.caption(provider_name)

            else:
                st.info("현재 한국에서 스트리밍 가능한 OTT 정보가 없습니다.")
        else:
            st.info("한국 시청 가능 정보를 찾을 수 없습니다.")
        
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

        # YouTube 영상 (기존 로직 유지)
        st.markdown("### 🎥 관련 YouTube 영상")
        youtube_queries = [f"{detail['title']} 리뷰", f"{detail['title']} trailer", f"{detail['title']} OST"]
        seen_video_ids = set()
        youtube_cols = st.columns(3)
        col_idx = 0
        
        for query in youtube_queries:
            videos = youtube_search(query, max_results=3)
            for item in videos.get('items', []):
                video_id = item['id']['videoId']
                if video_id not in seen_video_ids:
                    seen_video_ids.add(video_id)
                    
                    with youtube_cols[col_idx % 3]:
                        st.video(f"https://www.youtube.com/watch?v={video_id}")
                        st.caption(item['snippet']['title'])
                    col_idx += 1
                    if col_idx >= 3:
                        break
            if col_idx >= 3:
                break
    else:
        st.error("영화 상세 정보를 불러오는 데 실패했습니다.")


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
    with tab1:
        st.header("🎬 영화 검색 서비스")
        movie_name = st.text_input("영화 제목을 입력하세요", key="tab1_search")

        if st.button("검색하기", key="tab1_btn"):
            if movie_name:
                search_data = search_movie(movie_name)
                if search_data["results"]:
                    st.session_state.search_results = search_data["results"][:12]
                    st.session_state.selected_movie_id = None
                    st.rerun()
                else:
                    st.error("검색 결과가 없습니다.")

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
                    recommendations = get_ai_movie_recommendations(user_query)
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
                                st.rerun() # <-- 재실행하여 상단 global check 로직을 타도록 함

                    else:
                        with col_info:
                            st.markdown(f"### {rec_title}")
                            st.write(f"🗣 **AI 추천 사유:** {rec_reason}")
                            st.caption("⚠️ TMDB에서 상세 정보를 찾을 수 없습니다.")
                    
                    st.divider()