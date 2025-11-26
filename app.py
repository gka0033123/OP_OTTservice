import streamlit as st
from dotenv import load_dotenv
import os
import requests
import datetime
from dateutil.relativedelta import relativedelta

# -----------------------------
# 초기 설정
# -----------------------------
load_dotenv()

TMDB_KEY = os.getenv("TMDB_API_KEY")
YOUTUBE_KEY = os.getenv("YOUTUBE_API_KEY")

st.set_page_config(page_title="영화 추천 & OTT 구독 캘린더", layout="wide")
st.title("🎬 영화 추천 & 📅 OTT 구독 관리 서비스")

# 세션 상태 초기화
if "selected_movie_id" not in st.session_state:
    st.session_state.selected_movie_id = None

if "search_results" not in st.session_state:
    st.session_state.search_results = []

if "subscriptions" not in st.session_state:
    st.session_state.subscriptions = []


# -----------------------------
# TMDB API 함수
# -----------------------------
def search_movie(query):
    url = "https://api.themoviedb.org/3/search/movie"
    params = {"api_key": TMDB_KEY, "query": query, "language": "ko-KR"}
    return requests.get(url, params=params).json()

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
# YouTube API 함수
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
    return requests.get(url, params=params).json()


# =============================
#           탭 구성
# =============================
tab1, tab2 = st.tabs(["🎬 영화 추천 서비스", "📅 OTT 구독 달력"])


# ============================================================
#                     🎬 TAB 1 — 영화 추천
# ============================================================
with tab1:
    st.header("🎬 영화 추천 서비스")

    # -----------------------
    # 검색 UI
    # -----------------------
    movie_name = st.text_input("영화 제목을 입력하세요")

    if st.button("검색하기"):
        if movie_name:
            search_data = search_movie(movie_name)

            if search_data["results"]:
                st.session_state.search_results = search_data["results"][:12]
                st.session_state.selected_movie_id = None
                st.rerun()
            else:
                st.error("검색 결과가 없습니다.")


    # -----------------------
    # 검색 결과 목록 표시
    # -----------------------
    if st.session_state.search_results and st.session_state.selected_movie_id is None:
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

                if st.button("이 영화 선택하기", key=f"select_{movie['id']}"):
                    st.session_state.selected_movie_id = movie["id"]
                    st.session_state.search_results = []
                    st.rerun()


    # -----------------------
    # 선택된 영화 상세 표시
    # -----------------------
    movie_id = st.session_state.selected_movie_id

    if movie_id:
        detail = get_movie_detail(movie_id)

        st.markdown("---")
        st.subheader("🎞 영화 정보")

        col1, col2 = st.columns([1, 2])

        with col1:
            if detail.get("poster_path"):
                st.image("https://image.tmdb.org/t/p/w500" + detail["poster_path"], width=300)

        with col2:
            st.markdown(f"### {detail['title']}")
            st.write(detail.get("overview", "설명이 없습니다."))
            st.write(f"⭐ 평점: {detail.get('vote_average')}")
            st.write(f"📅 개봉일: {detail.get('release_date')}")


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
        # 비슷한 영화 추천
        # -----------------------------
        st.markdown("---")
        st.subheader("🎯 비슷한 영화 추천")

        similar = get_similar_movies(movie_id)

        if similar["results"]:
            cols = st.columns(4)

            for idx, sim in enumerate(similar["results"][:8]):
                with cols[idx % 4]:
                    poster = sim.get("poster_path")
                    title = sim.get("title")

                    if poster:
                        url = "https://image.tmdb.org/t/p/w500" + poster
                        st.image(url, width=150)

                    st.caption(title)

                    if st.button("이 영화 보기 🔍", key=f"movie_{sim['id']}"):
                        st.session_state.selected_movie_id = sim["id"]
                        st.rerun()
        else:
            st.write("비슷한 영화가 없습니다.")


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
#              📅 TAB 2 — OTT 구독 달력 기능
# ============================================================
# … (생략 — 기존 import 등)

# OTT 요금제 & 가격 정보 (예시 데이터)
OTT_PLANS = {
    "Netflix": {
        "월간: Basic": 9900,
        "월간: Standard": 14500,
        "월간: Premium": 18500
    },
    "Disney+": {
        "월간: Standard": 9900,
        "연간: Yearly": 99000
    },
    "Wavve": {
        "월간: 베이직": 7900,
        "월간: 프리미엄": 11900
    },
    "TVING": {
        "월간: 기본": 10800
    },
    "Prime Video": {
        "월간: 월정액": 5500
    },
    "Apple TV+": {
        "월간: Standard": 6500
    },
    "기타": {
        "월간: 기본": 0
    }
}

# … (이전 코드)

with tab2:
    st.header("📅 나의 OTT 구독 달력")

    with st.form("subscription_form", clear_on_submit=True):
        name = st.selectbox("서비스 이름", list(OTT_PLANS.keys()))

        # 요금제 선택: 선택된 OTT의 플랜 불러오기
        plan_options = list(OTT_PLANS[name].keys())
        plan = st.selectbox("요금제 선택", plan_options)

        # 가격은 plan 기반으로 자동 설정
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
                "name": name,
                "plan": plan,
                "price": price,
                "start_date": start_date,
                "cycle": cycle,
                "next_payment": next_payment
            })

            st.success(f"{name} ({plan}) 구독이 추가되었습니다!")

    # 구독 목록 표시
    st.subheader("📌 내 구독 목록")

    if not st.session_state.subscriptions:
        st.info("아직 등록된 구독이 없습니다.")
    else:
        for sub in st.session_state.subscriptions:
            days_left = (sub["next_payment"] - datetime.date.today()).days
            st.markdown(f"""
            ### 🛎 {sub['name']} — {sub.get('plan', '')}
            - 최근 결제일: **{sub['start_date']}**  
            - 결제 주기: **{sub['cycle']}**  
            - 요금제 가격: **{sub['price']}원**  
            - 다음 결제일: **{sub['next_payment']}**  
            - 남은 기간: **D-{days_left}일**
            """)
            st.markdown("---")
