# api.py
import requests
import google.generativeai as genai
import streamlit as st
import json
from config import TMDB_KEY, YOUTUBE_KEY, GEMINI_KEY

# Gemini 설정
genai.configure(api_key=GEMINI_KEY)

@st.cache_resource
def get_gemini_model():
    system_instruction = (
        "당신은 영화 전문 큐레이터입니다. 사용자 요청에 따라 가장 적절하고 흥미로운 영화를 선별하고 추천해야 합니다."
        "답변은 반드시 한국어로 하며, 응답은 오직 지정된 JSON 형식으로만 출력해야 합니다."
        "출력 외의 다른 설명이나 문구는 절대 포함하지 마세요."
    )
    return genai.GenerativeModel('gemini-2.5-flash', system_instruction=system_instruction)

GEMINI_MODEL = get_gemini_model()

# --- TMDB API ---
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

def get_movie_rating(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/release_dates"
    params = {"api_key": TMDB_KEY}
    response = requests.get(url, params=params)
    data = response.json() if response.status_code == 200 else {}
    if "results" not in data: return None
    for entry in data["results"]:
        if entry["iso_3166_1"] == "KR":
            for item in entry["release_dates"]:
                if "certification" in item and item["certification"]:
                    return item["certification"]
    return None

def get_director(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/credits"
    params = {"api_key": TMDB_KEY, "language": "ko-KR"}
    response = requests.get(url, params=params)
    data = response.json() if response.status_code == 200 else {}
    directors = [member["name"] for member in data.get("crew", []) if member.get("job") == "Director"]
    return ", ".join(directors) if directors else "정보 없음"

def get_movie_genres(detail):
    genres = detail.get("genres", [])
    return [g["name"] for g in genres][:10]

# --- YouTube API ---
def youtube_search(query, max_results=5):
    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "key": YOUTUBE_KEY, "q": query, "part": "snippet", "type": "video",
        "maxResults": max_results, "regionCode": "KR"
    }
    response = requests.get(url, params=params)
    return response.json() if response.status_code == 200 else {}

# --- Gemini API ---
def get_ai_movie_recommendations(user_input, watched_history, current_user=None):
    model = GEMINI_MODEL
    
    history_titles = [item['title'] for item in watched_history]
    history_str = "\n".join(f"- {t}" for t in history_titles) if history_titles else "없음"

    user_favs = "없음"
    user_otts = "없음"
    
    if current_user:
        fav_list = current_user.get("favorites", [])
        if fav_list: user_favs = ", ".join(fav_list)
        ott_list = current_user.get("otts", [])
        if ott_list: user_otts = ", ".join(ott_list)

    prompt = f"""
    [사용자 프로필]
    1. 최근 본 영화: {history_str}
    2. 좋아하는 영화: {user_favs}
    3. 구독 중인 OTT: [{user_otts}]

    [현재 요청] "{user_input}"
    
    [추천 알고리즘 규칙]
    1. **Relevance**: 요청에 가장 잘 맞는 영화 최우선.
    2. **Accessibility**: 연관성이 비슷하면 구독 중인 OTT([{user_otts}]) 영화 우선.
    3. **Quality**: 구독 OTT에 없더라도 명작이면 추천.
    
    [출력 형식]
    반드시 JSON 형식(list of objects)으로만 응답하세요. reason에 OTT 텍스트 언급 금지.
    [
        {{ "title": "영화 제목", "reason": "추천 이유" }}, ...
    ]
    """
    try:
        response = model.generate_content(prompt)
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        st.error(f"AI 추천 오류: {e}")
        return []