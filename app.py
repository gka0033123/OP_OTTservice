import streamlit as st
import datetime
from dateutil.relativedelta import relativedelta
import api
import user_manager
import views
from config import OTT_PLANS, normalize_ott_name, TMDB_KEY

st.set_page_config(page_title="영화 추천 & OTT 구독 캘린더", layout="wide")

# ---------------------------------------------------------
# 1. 세션 상태 초기화
# ---------------------------------------------------------
if "selected_movie_id" not in st.session_state: st.session_state.selected_movie_id = None
if "search_results" not in st.session_state: st.session_state.search_results = []
if "ai_recommendations" not in st.session_state: st.session_state.ai_recommendations = []
if "is_logged_in" not in st.session_state: st.session_state.is_logged_in = False
if "current_user" not in st.session_state: st.session_state.current_user = None
if "active_tab" not in st.session_state: st.session_state.active_tab = "search"
# ★ NEW: 상세 페이지 유입 경로 추적 상태 추가
if "source_tab" not in st.session_state: st.session_state.source_tab = "search" 

# ---------------------------------------------------------
# 2. 로그인 상태에 따른 UI 분기
# ---------------------------------------------------------
if not st.session_state.is_logged_in:
    views.login_page()
else:
    # 2.1. 사이드바 (사용자 정보)
    with st.sidebar:
        st.success(f"👤 **{st.session_state.current_user['nickname']}**님 접속 중")
        st.markdown("---")
        st.markdown("❤️ **나의 찜 목록**")
        favs = st.session_state.current_user.get("favorites", [])
        if favs:
            for f in favs: st.write(f"- {f}")
        else:
            st.caption("아직 좋아요한 영화가 없습니다.")
        st.markdown("---")
        if st.button("로그아웃"):
            st.session_state.is_logged_in = False
            st.session_state.current_user = None
            st.session_state.selected_movie_id = None
            st.rerun()
            
    # ---------------------------------------------------------
    # 3. 메인 타이틀 및 글로벌 내비게이션 영역 (★항상 표시★)
    # ---------------------------------------------------------
    st.title("🎬 영화 추천 & 📅 OTT 구독 관리 서비스")
    
    # 세션 상태 초기화 후 탭 이동 함수
    def switch_to_tab(tab_name):
        st.session_state.selected_movie_id = None
        st.session_state.search_results = []
        st.session_state.ai_recommendations = []
        st.session_state.active_tab = tab_name
        st.session_state.source_tab = tab_name # ★ NEW: source_tab도 탭 이동 시 업데이트
        st.rerun()

    # 글로벌 내비게이션 버튼 배치
    nav_cols = st.columns(3)
    
    with nav_cols[0]:
        btn_search = st.button("🎬 영화 검색", key="nav_search", use_container_width=True)
    with nav_cols[1]:
        btn_calendar = st.button("📅 OTT 구독 달력", key="nav_calendar", use_container_width=True)
    with nav_cols[2]:
        btn_ai = st.button("🤖 AI 맞춤 추천", key="nav_ai", use_container_width=True)

    if btn_search: switch_to_tab("search")
    if btn_calendar: switch_to_tab("calendar")
    if btn_ai: switch_to_tab("ai")
    
    st.markdown("---") 

    # ---------------------------------------------------------
    # 4. 상세 정보 화면 표시 (Movie Detail View)
    # ---------------------------------------------------------
    
    if st.session_state.selected_movie_id:
        views.display_movie_details(st.session_state.selected_movie_id)
        
    # ---------------------------------------------------------
    # 5. 메인 탭 화면 표시 (Main Content View)
    # ---------------------------------------------------------
    else:
        
        # --- TAB 1: 영화 검색 ---
        if st.session_state.active_tab == "search":
            st.header("🎬 영화 검색 서비스")
            movie_name = st.text_input("영화 제목을 입력하세요", key="tab1_search")

            if st.button("검색하기", key="tab1_btn"):
                if movie_name:
                    search_data = api.search_movie(movie_name)
                    if search_data["results"]:
                        st.session_state.search_results = search_data["results"][:12]
                        st.session_state.selected_movie_id = None
                        st.session_state.ai_recommendations = [] 
                        st.rerun()
                    else:
                        st.error("검색 결과가 없습니다.")
            
            # 최근 본 영화 표시
            current_history = st.session_state.current_user.get('watched_history', [])
            if current_history:
                st.markdown("##### 🍿 최근 본 영화")
                cols = st.columns(len(current_history))
                for idx, item in enumerate(current_history):
                    with cols[idx]:
                        if item['poster_path']:
                            st.image("https://image.tmdb.org/t/p/w500" + item['poster_path'], width=150)
                        if st.button(item['title'], key=f"watched_btn_{item['id']}"):
                            st.session_state.selected_movie_id = item["id"]
                            # st.session_state.search_results = [] # ❌ REMOVED
                            st.session_state.source_tab = "search" # ★ ADDED
                            user_manager.add_to_watched_history(item['id'], item['title'], item['poster_path'])
                            st.rerun()
            st.markdown("---")

            if st.session_state.search_results:
                st.subheader("🔍 검색 결과")
                user_subscribed_otts_norm = [normalize_ott_name(o) for o in st.session_state.current_user.get("otts", [])]

                cols = st.columns(4)
                for idx, movie in enumerate(st.session_state.search_results):
                    with cols[idx % 4]:
                        poster = movie.get("poster_path")
                        if poster: st.image("https://image.tmdb.org/t/p/w500" + poster, width=150)
                        
                        c1, c2 = st.columns([3, 1])
                        with c1: st.caption(f"{movie.get('title')} ({movie.get('release_date', '')[:4]})")
                        with c2:
                            is_fav = movie.get('title') in st.session_state.current_user.get("favorites", [])
                            icon = "❤️" if is_fav else "🤍"
                            if st.button(icon, key=f"list_fav_{movie['id']}"):
                                user_manager.toggle_favorite(movie.get('title'))
                                st.rerun()

                        # OTT 아이콘 표시
                        providers_data = api.get_watch_providers(movie['id'])
                        if "results" in providers_data and "KR" in providers_data["results"]:
                            kr_providers = providers_data["results"]["KR"].get("flatrate", [])
                            if kr_providers:
                                icons_html = "<div style='display: flex; flex-wrap: wrap; gap: 5px; margin-top: 5px;'>"
                                for prov in kr_providers:
                                    p_name = prov["provider_name"]
                                    p_logo = prov["logo_path"]
                                    p_name_norm = normalize_ott_name(p_name)
                                    is_subscribed = p_name_norm in user_subscribed_otts_norm
                                    border_color = "#2ecc71" if is_subscribed else "#e74c3c"
                                    opacity = "1.0" if is_subscribed else "0.4"
                                    if p_logo:
                                        img_url = f"https://image.tmdb.org/t/p/w200{p_logo}"
                                        icons_html += f"<img src='{img_url}' style='width: 25px; height: 25px; border-radius: 5px; border: 2px solid {border_color}; opacity: {opacity}; object-fit: cover; margin-right: 2px;'>"
                                icons_html += "</div>"
                                st.markdown(icons_html, unsafe_allow_html=True)
                        
                        if st.button("선택", key=f"select_{movie['id']}"):
                            st.session_state.selected_movie_id = movie["id"]
                            # st.session_state.search_results = [] # ❌ REMOVED
                            st.session_state.source_tab = "search" # ★ ADDED
                            user_manager.add_to_watched_history(movie["id"], movie["title"], movie["poster_path"])
                            st.rerun()
            
        # --- TAB 2: OTT 구독 달력 ---
        elif st.session_state.active_tab == "calendar":
            st.header("📅 나의 OTT 구독 달력")
            with st.form("subscription_form", clear_on_submit=True):
                name = st.selectbox("서비스 이름", list(OTT_PLANS.keys()))
                plan_options = list(OTT_PLANS[name].keys())
                plan = st.selectbox("요금제 선택", plan_options)
                price = OTT_PLANS[name][plan]
                start_date = st.date_input("최근 결제일")
                cycle = st.radio("결제 주기", ["월간", "연간"], horizontal=True)
                
                if st.form_submit_button("추가하기"):
                    if cycle == "월간":
                        next_payment = start_date + relativedelta(months=1)
                    else:
                        next_payment = start_date + relativedelta(years=1)
                        
                    new_sub = {"name": name, "plan": plan, "price": price, "start_date": str(start_date), "cycle": cycle, "next_payment": str(next_payment)}
                    
                    subs = st.session_state.current_user.get('subscriptions', [])
                    subs.append(new_sub)
                    st.session_state.current_user['subscriptions'] = subs
                    
                    otts = st.session_state.current_user.get('otts', [])
                    if name not in otts:
                        otts.append(name)
                        st.session_state.current_user['otts'] = otts
                    
                    user_manager.update_current_user_data()
                    st.success(f"✅ {name} 구독 추가 및 연동 완료! 다음 결제일: {next_payment.strftime('%Y년 %m월 %d일')}")
            
            st.subheader("📌 내 구독 목록")
            user_subs = st.session_state.current_user.get('subscriptions', [])
            if not user_subs:
                st.info("구독 정보가 없습니다. 상단 폼을 이용해 추가해주세요.")
            else:
                total_monthly_cost = 0
                st.markdown("---")
                
                display_subs = sorted(user_subs, key=lambda x: datetime.datetime.strptime(x["next_payment"], "%Y-%m-%d").date())

                for sub in display_subs:
                    nxt = datetime.datetime.strptime(sub["next_payment"], "%Y-%m-%d").date()
                    days_left = (nxt - datetime.date.today()).days
                    price = sub['price']
                    
                    monthly_price = price / 12 if sub['cycle'] == "연간" else price
                    total_monthly_cost += monthly_price

                    emoji = "🔔" if days_left <= 7 else "✅"
                    
                    st.markdown(f"""
                    #### {emoji} {sub['name']} ({sub['plan']})
                    * **다음 결제일:** {nxt.strftime('%Y년 %m월 %d일')} (D-{days_left}일)
                    * **결제 금액:** {price:,}원 ({sub['cycle']})
                    * **월 평균 비용:** {int(monthly_price):,}원
                    """)
                    st.divider()
                
                st.markdown(f"## 💰 월 예상 총 지출 금액: {int(total_monthly_cost):,}원")

        # --- TAB 3: AI 맞춤 추천 ---
        elif st.session_state.active_tab == "ai":
            st.header("🤖 AI 영화 큐레이터")
            user_query = st.text_area("어떤 영화를 찾고 계신가요? (예: 주말에 가족과 볼만한 액션 영화, 스트레스 풀리는 코미디)", height=100)
            if st.button("AI에게 추천받기 ✨", key="ai_recommend_btn"):
                if user_query:
                    with st.spinner("Gemini가 영화를 고르고 있습니다... 🤔"):
                        current_history = st.session_state.current_user.get('watched_history', [])
                        recommendations = api.get_ai_movie_recommendations(user_query, current_history, st.session_state.current_user)
                        st.session_state.ai_recommendations = recommendations
                else:
                    st.warning("내용을 입력해주세요!")

            if st.session_state.ai_recommendations:
                st.subheader("🎬 Gemini의 추천 리스트")
                user_subscribed_otts_norm = [normalize_ott_name(o) for o in st.session_state.current_user.get("otts", [])]
                
                for rec in st.session_state.ai_recommendations:
                    rec_title = rec.get("title")
                    rec_reason = rec.get("reason")
                    tmdb_result = api.search_movie(rec_title)
                    
                    with st.container():
                        col_img, col_info = st.columns([1, 3])
                        
                        if tmdb_result["results"]:
                            best_match = tmdb_result["results"][0]
                            poster_path = best_match.get("poster_path")
                            movie_id = best_match.get("id")
                            
                            with col_img:
                                if poster_path: st.image("https://image.tmdb.org/t/p/w500" + poster_path, use_container_width=True)
                                
                                # OTT 아이콘 표시
                                providers_data = api.get_watch_providers(movie_id)
                                if "results" in providers_data and "KR" in providers_data["results"]:
                                    kr_providers = providers_data["results"]["KR"].get("flatrate", [])
                                    if kr_providers:
                                        icons_html = "<div style='display: flex; flex-wrap: wrap; gap: 5px; margin-top: 5px;'>"
                                        for prov in kr_providers:
                                            p_name = prov["provider_name"]
                                            p_logo = prov["logo_path"]
                                            p_name_norm = normalize_ott_name(p_name)
                                            is_subscribed = p_name_norm in user_subscribed_otts_norm
                                            border_color = "#2ecc71" if is_subscribed else "#e74c3c"
                                            opacity = "1.0" if is_subscribed else "0.4"
                                            if p_logo:
                                                img_url = f"https://image.tmdb.org/t/p/w200{p_logo}"
                                                icons_html += f"<img src='{img_url}' style='width: 30px; height: 30px; border-radius: 5px; border: 2px solid {border_color}; opacity: {opacity}; object-fit: cover; margin-right: 2px;'>"
                                        icons_html += "</div>"
                                        st.markdown(icons_html, unsafe_allow_html=True)
                            
                            with col_info:
                                st.markdown(f"### {best_match['title']} ({best_match.get('release_date', '')[:4]})")
                                st.info(f"🗣 **AI 추천 사유:** {rec_reason}")
                                st.write(f"⭐ 평점: {best_match.get('vote_average'):.1f}")
                                if st.button("이 영화 자세히 보기", key=f"ai_btn_{best_match['id']}"):
                                    st.session_state.selected_movie_id = best_match["id"]
                                    # st.session_state.search_results = [] # ❌ REMOVED
                                    st.session_state.source_tab = "ai" # ★ ADDED
                                    user_manager.add_to_watched_history(best_match["id"], best_match["title"], best_match["poster_path"])
                                    st.rerun()
                        else:
                            with col_info:
                                st.markdown(f"### {rec_title}")
                                st.write(f"🗣 **AI 추천 사유:** {rec_reason}")
                                st.caption("⚠️ TMDB에서 상세 정보를 찾을 수 없습니다.")
                        st.divider()