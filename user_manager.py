import os
import json
import streamlit as st
from config import USER_DATA_FILE

# ---------------------------------------------------------
# 1. 파일 입출력 및 데이터 갱신
# ---------------------------------------------------------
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
        if nickname in users:
            users[nickname].update(st.session_state.current_user)
            save_user_data(users)

# ---------------------------------------------------------
# 2. 회원가입 및 로그인
# ---------------------------------------------------------
def register_user(nickname, password):
    """신규 회원 가입"""
    users = load_user_data()
    if nickname in users:
        return False, "이미 존재하는 닉네임입니다."
    
    users[nickname] = {
        "password": password,
        "nickname": nickname,
        "favorites": [],
        "otts": [],
        "subscriptions": [],
        "watched_history": []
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
        # 데이터 초기화 (필드 누락 방지)
        for key in ['favorites', 'otts', 'subscriptions', 'watched_history']:
            user_data.setdefault(key, [])
        return True, user_data
    else:
        return False, "비밀번호가 일치하지 않습니다."

# ---------------------------------------------------------
# 3. 사용자 데이터 조작 헬퍼 함수 (★ 여기가 중요합니다 ★)
# ---------------------------------------------------------
def add_to_watched_history(movie_id, title, poster_path):
    """시청 기록을 업데이트하고 파일에 저장합니다."""
    if st.session_state.is_logged_in and st.session_state.current_user:
        history = st.session_state.current_user.get('watched_history', [])
        # 중복 제거
        history = [item for item in history if item['id'] != movie_id]
        # 맨 앞에 추가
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
        st.toast(msg)