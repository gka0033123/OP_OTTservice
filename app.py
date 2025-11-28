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
USER_DATA_FILE = "users.json"  # 사용자 정보 저장 파일

# Gemini 설정
genai.configure(api_key=GEMINI_KEY)

st.set_page_config(page_title="영화 추천 & OTT 구독 캘린더", layout="wide")

# -----------------------------
# [UPDATE] 사용자 데이터 관리 함수
# -----------------------------
def load_user_data():
    """users.json 파일에서 사용자 데이터를 읽어옵니다."""
    if not os.path.exists(USER_DATA_FILE):
        return {}
    try:
        with open(USER_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}

def save_user_data(data):
    """사용자 데이터를 users.json 파일에 저장합니다."""
    with open(USER_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def update_current_user_data():
    """현재 로그인한 사용자의 세션 정보를 파일에 업데이트합니다."""
    if st.session_state.is_logged_in and st.session_state.current_user:
        nickname = st.session_state.current_user['nickname']
        users = load_user_data()
        # 현재 세션의 정보를 최신으로 간주하고 파일에 덮어씁니다.
        # (비밀번호 등 기본 정보는 유지하면서 동적 데이터만 업데이트)
        if nickname in users:
            users[nickname].update(st.session_state.current_user)
            save_user_data(users)

def register_user(nickname, password):
    """[UPDATE] 신규 회원 가입 (입력 항목 간소화)"""
    users = load_user_data()
    if nickname in users:
        return False, "이미 존재하는 닉네임입니다."
    
    # 초기 데이터 구조 생성
    users[nickname] = {
        "password": password,
        "nickname": nickname,
        "favorites": [],          # 좋아요한 영화 목록 (제목 저장)
        "otts": [],               # 구독 중인 OTT 이름 목록 (AI 추천용)
        "subscriptions": [],      # OTT 구독 상세 정보 (달력용)
        "watched_history": []     # 시청 기록
    }
    save_user_data(users)
    return True, "회원가입 성공! 로그인해주세요."

def login_user(nickname, password):
    """로그인 처리 및 데이터 로드"""
    users = load_user_data()
    if nickname not in users:
        return False, "존재하지 않는 닉네임입니다."
    
    if users[nickname]["password"] == password:
        user_data = users[nickname]
        # 데이터 구조 호환성 확인 (기존 사용자를 위해 키가 없으면 초기화)
        user_data.setdefault('favorites', [])
        user_data.setdefault('otts', [])
        user_data.setdefault('subscriptions', [])
        user_data.setdefault('watched_history', [])
        return True, user_data
    else:
        return False, "비밀번호가 일치하지 않습니다."

# -----------------------------
# 세션 상태 초기화
# -----------------------------
if "selected_movie_id" not in st.session_state:
    st.session_state.selected_movie_id = None
if "search_results" not in st.session_state:
    st.session_state.search_results = []
if "ai_recommendations" not in st.session_state:
    st.session_state.ai_recommendations = []
    
# 로그인 관련 세션
if "is_logged_in" not in st.session_state:
    st.session_state.is_logged_in = False
if "current_user" not in st.session_state:
    st.session_state.current_user = None 


# -----------------------------
# Gemini 모델 캐싱
# -----------------------------
@st.cache_resource
def get_gemini_model():
    system_instruction = (
        "당신은 영화 전문 큐레이터입니다. 사용자 요청에 따라 가장 적절하고 흥미로운 영화를 선별하고 추천해야 합니다."
        "답변은 반드시 한국어로 하며, 응답은 오직 지정된 JSON 형식으로만 출력해야 합니다."
        "출력 외의 다른 설명이나 문구는 절대 포함하지 마세요."
    )
    return genai.GenerativeModel('gemini-2.5-flash', system_instruction=system_instruction)

GEMINI_MODEL = get_gemini_model()


# -----------------------------
# OTT 요금제 데이터
# -----------------------------
OTT_PLANS = {
    "Netflix": {"월간: Basic": 9900, "월간: Standard": 14500, "월간: Premium": 18500},
    "Disney+": {"월간: Standard": 9900, "연간: Yearly": 99000},
    "Wavve": {"월간: 베이직": 7900, "월간: 프리미엄": 11900},
    "TVING": {"월간: 기본": 10800},
    "Prime Video": {"월간: 월정액": 5500},
    "Apple TV+": {"월간: Standard": 6500},
    "Watcha": {"월간: 베이직": 7900, "월간: 프리미엄": 12900},
    "Coupang Play": {"월간: 로켓와우": 4990},
    "기타": {"월간: 기본": 0}
}


# -----------------------------
# API 관련 함수들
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

def get_similar_movies(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/similar"
    params = {"api_key": TMDB_KEY, "language": "ko-KR"}
    response = requests.get(url, params=params)
    return response.json() if response.status_code == 200 else {"results": []}

def youtube_search(query, max_results=5):
    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "key": YOUTUBE_KEY, "q": query, "part": "snippet", "type": "video",
        "maxResults": max_results, "regionCode": "KR"
    }
    response = requests.get(url, params=params)
    return response.json() if response.status_code == 200 else {}

def get_ai_movie_recommendations(user_input, watched_history):
    model = GEMINI_MODEL
    
    # 1. 최근 본 영화 기록
    history_titles = [item['title'] for item in watched_history]
    history_str = "\n".join(f"- {t}" for t in history_titles) if history_titles else "없음"

    # 2. [UPDATE] 사용자 정보(좋아요 한 영화) 반영
    user_favs = "없음"
    if st.session_state.is_logged_in and st.session_state.current_user:
        fav_list = st.session_state.current_user.get("favorites", [])
        if fav_list:
            user_favs = ", ".join(fav_list)

    prompt = f"""
    [입력 정보]
    1. 사용자의 최근 앱 내 활동 (본 영화):
    {history_str}
    
    2. 사용자가 '좋아요'를 누른 영화 (선호 취향):
    {user_favs}

    3. 사용자가 현재 원하는 영화 설명:
    "{user_input}"
    
    [추천 원칙]
    - 사용자의 평소 취향(2번)을 기본 베이스로 고려하되, 현재 요구사항(3번)을 가장 우선시하세요.
    - 최근 활동(1번)이 현재 요구와 관련 있다면 참고하고, 아니면 무시하세요.
    - 총 3~4편 추천. JSON 형식 준수.

    [출력 형식]
    [
        {{
            "title": "영화 제목",
            "reason": "추천 이유 (1~2문장)"
        }},
        ...
    ]
    """
    try:
        response = model.generate_content(prompt)
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        st.error(f"AI 추천 오류: {e}")
        return []

# -----------------------------
# [UPDATE] 데이터 조작 헬퍼 함수
# -----------------------------
def add_to_watched_history(movie_id, title, poster_path):
    """시청 기록을 업데이트하고 파일에 저장합니다."""
    if st.session_state.is_logged_in and st.session_state.current_user:
        history = st.session_state.current_user.get('watched_history', [])
        # 중복 제거
        history = [item for item in history if item['id'] != movie_id]
        # 새 항목 추가
        history.insert(0, {'id': movie_id, 'title': title, 'poster_path': poster_path})
        # 최대 10개 유지
        st.session_state.current_user['watched_history'] = history[:10]
        update_current_user_data()

def toggle_favorite(movie_title):
    """좋아요(Favorites) 상태를 토글하고 파일에 저장합니다."""
    if st.session_state.is_logged_in and st.session_state.current_user:
        favs = st.session_state.current_user.get('favorites', [])
        if movie_title in favs:
            favs.remove(movie_title)
            msg = f"💔 '{movie_title}' 좋아요 취소"
        else:
            favs.append(movie_title)
            msg = f"❤️ '{movie_title}' 좋아요!"
        st.session_state.current_user['favorites'] = favs
        update_current_user_data()
        st.toast(msg) # 토스트 메시지로 알림

# -----------------------------
# 상세 정보 표시 함수
# -----------------------------
def display_movie_details(movie_id):
    if st.button("⬅️ 검색/추천 화면으로 돌아가기", key="back_from_detail_global"):
        st.session_state.selected_movie_id = None
        st.session_state.search_results = []
        st.session_state.ai_recommendations = []
        st.rerun()

    detail = get_movie_detail(movie_id)

    if detail.get("title"):
        st.header(detail.get("title"))
        col1, col2 = st.columns([1, 2])
        
        with col1:
            poster_path = detail.get("poster_path")
            if poster_path:
                st.image("https://image.tmdb.org/t/p/w500" + poster_path, use_container_width=True)
            
            # [NEW] 상세 화면 좋아요 버튼
            movie_title = detail.get("title")
            is_fav = False
            if st.session_state.is_logged_in and st.session_state.current_user:
                if movie_title in st.session_state.current_user.get("favorites", []):
                    is_fav = True
            
            # 버튼 라벨과 키 설정
            fav_label = "❤️ 좋아요 취소" if is_fav else "🤍 좋아요"
            if st.button(fav_label, key=f"detail_fav_{movie_id}"):
                toggle_favorite(movie_title)
                st.rerun()

        with col2:
            st.subheader("기본 정보")
            st.write(f"**원제:** {detail.get('original_title', 'N/A')}")
            st.write(f"**개봉일:** {detail.get('release_date', 'N/A')}")
            st.write(f"**평점:** ⭐ {detail.get('vote_average', 0.0):.1f} / 10")
            st.write(f"**장르:** {', '.join([g['name'] for g in detail.get('genres', [])])}")

        st.markdown("### 📜 줄거리")
        st.write(detail.get('overview', '줄거리 정보가 없습니다.'))

        st.markdown("---")
        st.subheader("📺 시청 가능한 OTT")
        st.caption("아이콘을 클릭하면 TMDB 통합 시청 정보 페이지로 이동합니다.")
        providers = get_watch_providers(movie_id)
        
        user_otts = []
        if st.session_state.is_logged_in and st.session_state.current_user:
            user_otts = st.session_state.current_user.get("otts", [])

        if "results" in providers and "KR" in providers["results"]:
            kr = providers["results"]["KR"]
            ott_link = kr.get("link")
            flatrate = kr.get("flatrate", [])

            if flatrate:
                cols = st.columns(6)
                for idx, ott in enumerate(flatrate):
                    with cols[idx % 6]:
                        logo = ott.get("logo_path")
                        name = ott.get("provider_name")
                        
                        is_subscribed = name in user_otts
                        border_style = "border: 3px solid #E50914; border-radius: 10px;" if is_subscribed else ""
                        
                        if logo:
                            logo_url = "https://image.tmdb.org/t/p/w200" + logo
                            st.markdown(
                                f"""
                                <div style="{border_style} display: inline-block; overflow: hidden;">
                                <a href="{ott_link}" target="_blank">
                                    <img src="{logo_url}" width="60" style="border-radius: 5px;"/>
                                </a>
                                </div>
                                """,
                                unsafe_allow_html=True
                            )
                        
                        caption_text = f"✅ {name}" if is_subscribed else name
                        st.caption(caption_text)
            else:
                st.write("한국에서 정액제로 이용 가능한 OTT 정보가 없습니다.")
        else:
            st.write("OTT 정보가 없습니다.")
        
        st.markdown("---")
        st.markdown("### 🎬 이 영화와 유사한 추천 작품")
        similar_movies_data = get_similar_movies(movie_id)
        similar_results = similar_movies_data.get("results", [])
        if similar_results:
            cols = st.columns(4) 
            for idx, movie in enumerate(similar_results[:8]):
                with cols[idx % 4]:
                    poster = movie.get("poster_path")
                    title = movie.get("title")
                    year = movie.get("release_date", "")[:4]
                    if poster:
                        st.image("https://image.tmdb.org/t/p/w500" + poster, width=150)
                    if st.button(f"{title} ({year})", key=f"similar_{movie['id']}"):
                        st.session_state.selected_movie_id = movie["id"]
                        add_to_watched_history(movie["id"], movie["title"], movie["poster_path"])
                        st.rerun()
        else:
            st.info("유사한 추천 영화를 찾지 못했습니다.")

        st.markdown("---")
        st.subheader("📺 YouTube 추천 영상")
        search_terms = [f"{detail['title']} review", f"{detail['title']} trailer", f"{detail['title']} OST"]
        videos = []
        for term in search_terms:
            result = youtube_search(term, max_results=2)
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
        for idx, v in enumerate(unique_videos[:6]):
            video_id = v["id"]["videoId"]
            with video_cols[idx % 3]:
                st.video(f"https://www.youtube.com/watch?v={video_id}")


# ============================================================
# 로그인 페이지 UI
# ============================================================
def login_page():
    st.title("🎬 영화 추천 서비스 - 로그인")
    
    menu = ["로그인", "회원가입"]
    choice = st.sidebar.selectbox("메뉴", menu)

    if choice == "로그인":
        st.subheader("로그인")
        
        nickname = st.text_input("닉네임")
        password = st.text_input("비밀번호", type="password")
        
        if st.button("로그인 하기"):
            is_success, user_data = login_user(nickname, password)
            if is_success:
                st.session_state.is_logged_in = True
                st.session_state.current_user = user_data
                st.success(f"환영합니다, {nickname}님!")
                st.rerun()
            else:
                st.error(user_data)

    elif choice == "회원가입":
        st.subheader("회원가입")
        new_nickname = st.text_input("사용할 닉네임")
        new_password = st.text_input("비밀번호", type="password")
        
        if st.button("가입하기"):
            if new_nickname and new_password:
                # [UPDATE] 인자 간소화
                success, msg = register_user(new_nickname, new_password)
                if success:
                    st.success(msg)
                    st.info("로그인 메뉴로 이동해서 로그인해주세요.")
                else:
                    st.error(msg)
            else:
                st.warning("닉네임과 비밀번호는 필수입니다.")


# ============================================================
# 메인 애플리케이션 흐름 제어
# ============================================================

if not st.session_state.is_logged_in:
    login_page()

else:
    # 사이드바
    with st.sidebar:
        st.success(f"👤 **{st.session_state.current_user['nickname']}**님 접속 중")
        
        # 내 좋아요 목록 표시
        st.markdown("---")
        st.markdown("❤️ **나의 찜 목록**")
        favs = st.session_state.current_user.get("favorites", [])
        if favs:
            for f in favs:
                st.write(f"- {f}")
        else:
            st.caption("아직 좋아요한 영화가 없습니다.")

        st.markdown("---")
        if st.button("로그아웃"):
            st.session_state.is_logged_in = False
            st.session_state.current_user = None
            st.session_state.selected_movie_id = None
            st.rerun()
            
    st.title("🎬 영화 추천 & 📅 OTT 구독 관리 서비스")
    
    if st.session_state.selected_movie_id:
        display_movie_details(st.session_state.selected_movie_id)
    else:
        tab1, tab2, tab3 = st.tabs(["🎬 영화 검색", "📅 OTT 구독 달력", "🤖 AI 맞춤 추천"])

        # --- TAB 1: 영화 검색 ---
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
            
            # [UPDATE] 최근 본 영화 (파일 저장된 기록 로드)
            current_history = st.session_state.current_user.get('watched_history', [])
            if current_history:
                st.markdown("##### 🍿 최근 본 영화")
                history_cols = st.columns(len(current_history))
                for idx, item in enumerate(current_history):
                    with history_cols[idx]:
                        if item['poster_path']:
                            st.image("https://image.tmdb.org/t/p/w500" + item['poster_path'], width=150)
                        else:
                            st.caption("🖼 이미지 없음")
                        if st.button(item['title'], key=f"watched_btn_{item['id']}"):
                            st.session_state.selected_movie_id = item["id"]
                            st.session_state.search_results = []
                            add_to_watched_history(item['id'], item['title'], item['poster_path'])
                            st.rerun()
            st.markdown("---")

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
                        
                        # [NEW] 검색 결과 카드에 좋아요 버튼 추가
                        c1, c2 = st.columns([3, 1])
                        with c1:
                            st.caption(f"{title} ({year})")
                        with c2:
                            is_fav = title in st.session_state.current_user.get("favorites", [])
                            icon = "❤️" if is_fav else "🤍"
                            if st.button(icon, key=f"list_fav_{movie['id']}"):
                                toggle_favorite(title)
                                st.rerun()
                                
                        if st.button("선택", key=f"select_{movie['id']}"):
                            st.session_state.selected_movie_id = movie["id"]
                            st.session_state.search_results = []
                            add_to_watched_history(movie["id"], movie["title"], movie["poster_path"])
                            st.rerun()

        # --- TAB 2: OTT 구독 달력 ---
        with tab2:
            st.header("📅 나의 OTT 구독 달력")
            st.info("💡 여기서 구독을 추가하면 AI 추천 시 해당 OTT를 보유한 것으로 인식합니다.")
            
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
                    
                    # [UPDATE] 구독 추가 시 session_state의 current_user 업데이트
                    new_sub = {
                        "name": name, "plan": plan, "price": price,
                        "start_date": str(start_date), "cycle": cycle, "next_payment": str(next_payment)
                    }
                    
                    # 1. 구독 리스트 업데이트
                    subs = st.session_state.current_user.get('subscriptions', [])
                    subs.append(new_sub)
                    st.session_state.current_user['subscriptions'] = subs
                    
                    # 2. OTT 이름 리스트 업데이트 (AI 추천 및 시각적 강조용)
                    otts = st.session_state.current_user.get('otts', [])
                    if name not in otts:
                        otts.append(name)
                        st.session_state.current_user['otts'] = otts
                    
                    # 3. 파일 저장
                    update_current_user_data()
                    st.success(f"{name} 구독 추가 및 연동 완료!")

            st.subheader("📌 내 구독 목록")
            user_subs = st.session_state.current_user.get('subscriptions', [])
            if not user_subs:
                st.info("구독 정보가 없습니다.")
            else:
                for sub in user_subs:
                    # 날짜 문자열 파싱
                    nxt = datetime.datetime.strptime(sub["next_payment"], "%Y-%m-%d").date()
                    days_left = (nxt - datetime.date.today()).days
                    st.success(f"{sub['name']} ({sub['plan']}) - D-{days_left}일 ({sub['next_payment']})")

        # --- TAB 3: AI 맞춤 추천 ---
        with tab3:
            st.header("🤖 AI 영화 큐레이터")
            st.write("원하는 분위기, 배우, 소재 등을 자유롭게 적어주세요.")
            
            user_query = st.text_area("어떤 영화를 찾고 계신가요?", height=100)
            
            if st.button("AI에게 추천받기 ✨", key="ai_recommend_btn"):
                if user_query:
                    with st.spinner("Gemini가 영화를 고르고 있습니다... 🤔"):
                        current_history = st.session_state.current_user.get('watched_history', [])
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
                                
                                if st.button("이 영화 자세히 보기", key=f"ai_btn_{best_match['id']}"):
                                    st.session_state.selected_movie_id = best_match["id"]
                                    st.session_state.search_results = []
                                    add_to_watched_history(best_match["id"], best_match["title"], best_match["poster_path"])
                                    st.rerun()
                        else:
                            with col_info:
                                st.markdown(f"### {rec_title}")
                                st.write(f"🗣 **AI 추천 사유:** {rec_reason}")
                                st.caption("⚠️ TMDB에서 상세 정보를 찾을 수 없습니다.")
                        st.divider()