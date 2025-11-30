# views.py

import streamlit as st
import api
from user_manager import add_to_watched_history, toggle_favorite, login_user, register_user
from config import normalize_ott_name

def display_movie_details(movie_id):
    
    # ★ 수정된 로직: 돌아갈 탭에 따라 버튼 텍스트와 로직을 결정합니다. ★
    source = st.session_state.get("source_tab", "search")
    
    if source == "search":
        button_label = "⬅️ 검색 결과 화면으로 돌아가기"
    elif source == "ai":
        button_label = "⬅️ AI 추천 화면으로 돌아가기"
    else:
        button_label = "⬅️ 메인 화면으로 돌아가기" 
        
    if st.button(button_label, key="back_from_detail_global"):
        # selected_movie_id 해제
        st.session_state.selected_movie_id = None
        # 돌아왔을 때 활성화할 탭을 source_tab으로 설정
        st.session_state.active_tab = source 
        st.rerun()

    detail = api.get_movie_detail(movie_id)
    director = api.get_director(movie_id)
    rating = api.get_movie_rating(movie_id)

    # ... (나머지 display_movie_details 함수 내용은 그대로 유지)
    # ... (toggle_favorite, add_to_watched_history 호출 시 user_manager. 없이 호출하는 것은 그대로 유지)
    
    if detail.get("title"):
        st.header(detail.get("title"))
        col1, col2 = st.columns([1, 2])
        
        with col1:
            poster_path = detail.get("poster_path")
            if poster_path:
                st.image("https://image.tmdb.org/t/p/w500" + poster_path, use_container_width=True)
            
            movie_title = detail.get("title")
            is_fav = False
            if st.session_state.is_logged_in and st.session_state.current_user:
                if movie_title in st.session_state.current_user.get("favorites", []):
                    is_fav = True
            
            fav_label = "❤️ 좋아요 취소" if is_fav else "🤍 좋아요"
            if st.button(fav_label, key=f"detail_fav_{movie_id}"):
                toggle_favorite(movie_title) 
                st.rerun()

        with col2:
            title_html = f"<h3 style='margin:0;'>{detail['title']}</h3>"
            rating_styles = {
                "전체관람가": ("#2ecc71", "ALL"), "ALL": ("#2ecc71", "ALL"), "0": ("#2ecc71", "ALL"),
                "12": ("#e8b40f", "12+"), "15": ("#e67e22", "15+"),
                "18": ("#e74c3c", "19+"), "19": ("#e74c3c", "19+"),
            }
            if rating:
                color, label = rating_styles.get(rating, ("#7f8c8d", f"{rating}"))
                rating_html = f"<span style='display:inline-block; background:{color}; color:white; padding:3px 8px; border-radius:8px; font-size:15px; margin-left:6px; font-weight:bold; vertical-align:middle;'>{label}</span>"
            else:
                rating_html = "<span style='color:#888;font-size:12px; margin-left:6px;'>⚠ 등급 정보 없음</span>"

            st.markdown(f"<div style='display:flex;align-items:center;'>{title_html}{rating_html}</div>", unsafe_allow_html=True)
            st.write(detail.get("overview", "설명이 없습니다."))

            genres = api.get_movie_genres(detail)
            if genres:
                tags_html = '<div style="white-space: nowrap; margin-top:5px;">' + "".join(
                    f'<span style="display:inline-block; background:#e7f0ff; color:#2980b9; border:1px solid #2980b9; padding:5px 10px; border-radius:15px; margin:3px; font-size:12px; font-weight:600;">#{genre}</span>'
                    for genre in genres
                ) + "</div>"
                st.markdown(tags_html, unsafe_allow_html=True)
            else:
                st.caption("장르 정보 없음")
            
            st.write(" ")
            st.write(f"👤 **감독:** {director}")
            st.write(f"⭐ **평점:** {detail.get('vote_average', 0.0):.1f} / 10")
            st.write(f"📅 **개봉일:** {detail.get('release_date', 'N/A')}")
            st.write(f"⏱️ **러닝타임:** {detail.get('runtime', 'N/A')}분")

        # OTT 제공처
        st.markdown("---")
        st.subheader("📺 시청 가능한 OTT")
        st.caption("아이콘을 클릭하면 TMDB 통합 시청 정보 페이지로 이동합니다.")

        providers = api.get_watch_providers(movie_id)
        
        user_subscribed_otts_norm = []
        if st.session_state.is_logged_in and st.session_state.current_user:
            raw_otts = st.session_state.current_user.get("otts", [])
            user_subscribed_otts_norm = [normalize_ott_name(o) for o in raw_otts]

        if "results" in providers and "KR" in providers["results"]:
            kr = providers["results"]["KR"]
            ott_link = kr.get("link")
            flatrate = kr.get("flatrate", [])

            if flatrate:
                icons_html = "<div style='display: flex; flex-wrap: wrap; gap: 15px; margin-top: 15px;'>"
                for ott in flatrate:
                    p_name = ott.get("provider_name")
                    p_logo = ott.get("logo_path")
                    if p_logo:
                        p_name_norm = normalize_ott_name(p_name)
                        is_subscribed = p_name_norm in user_subscribed_otts_norm
                        border_color = "#2ecc71" if is_subscribed else "#e74c3c"
                        tooltip = f"✅ 시청 가능 ({p_name})" if is_subscribed else f"🔒 미구독 ({p_name})"
                        opacity = "1.0" if is_subscribed else "0.7"
                        logo_url = "https://image.tmdb.org/t/p/w200" + p_logo
                        icons_html += f"<div style='text-align: center;'><a href=\"{ott_link}\" target=\"_blank\" title=\"{tooltip}\"><img src=\"{logo_url}\" style=\"width: 60px; height: 60px; border-radius: 10px; border: 3px solid {border_color}; object-fit: cover; opacity: {opacity};\"/></a></div>"
                icons_html += "</div>"
                st.markdown(icons_html, unsafe_allow_html=True)
            else:
                st.write("한국에서 정액제로 이용 가능한 OTT 정보가 없습니다.")
        else:
            st.write("OTT 정보가 없습니다.")

        st.markdown("---")
        st.subheader("🎬 이 영화와 유사한 추천 작품")
        similar = api.get_similar_movies(movie_id)
        if similar.get("results"):
            cols = st.columns(4) 
            for idx, movie in enumerate(similar["results"][:8]):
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
            result = api.youtube_search(term, max_results=2)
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
                success, msg = register_user(new_nickname, new_password) 
                if success:
                    st.success(msg)
                    st.info("로그인 메뉴로 이동해서 로그인해주세요.")
                else:
                    st.error(msg)
            else:
                st.warning("닉네임과 비밀번호는 필수입니다.")