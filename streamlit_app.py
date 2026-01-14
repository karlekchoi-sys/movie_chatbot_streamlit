#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
영화 추천 챗봇 - Streamlit 웹 앱
TMDB API를 사용한 실시간 영화 검색 및 추천 시스템
"""

import streamlit as st
import requests
import random
import os
from typing import List, Dict, Optional

# 페이지 설정
st.set_page_config(
    page_title="영화 추천 챗봇 🎬",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# TMDB API 설정
# API 키는 Streamlit secrets에서 가져옵니다 (보안)
# 배포 시: Streamlit Cloud의 Settings → Secrets에서 설정
# 로컬 개발 시: .streamlit/secrets.toml 파일에 설정
try:
    if "TMDB_API_KEY" in st.secrets:
        TMDB_API_KEY = st.secrets["TMDB_API_KEY"]
    else:
        # secrets에 키가 없는 경우 환경 변수에서 시도
        TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
        if not TMDB_API_KEY:
            # 개발용 기본값 (배포 시에는 사용하지 않음)
            TMDB_API_KEY = "b0c84e5a06beeb0f9eb4256ee0316f65"
            st.warning("⚠️ TMDB API 키가 secrets에 설정되지 않았습니다. 배포 시에는 반드시 설정해주세요!")
except Exception:
    # secrets가 없는 경우 환경 변수에서 시도
    TMDB_API_KEY = os.getenv("TMDB_API_KEY", "b0c84e5a06beeb0f9eb4256ee0316f65")
    if TMDB_API_KEY == "b0c84e5a06beeb0f9eb4256ee0316f65":
        st.warning("⚠️ TMDB API 키가 설정되지 않았습니다. 배포 시에는 반드시 설정해주세요!")

TMDB_BASE_URL = 'https://api.themoviedb.org/3'
TMDB_IMAGE_BASE_URL = 'https://image.tmdb.org/t/p/w500'

# 장르 ID 매핑 (TMDB 기준)
GENRE_IDS = {
    '액션': 28,
    '코미디': 35,
    '드라마': 18,
    '공포': 27,
    'SF': 878
}

# 세션 상태 초기화
if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'pending_request' not in st.session_state:
    st.session_state.pending_request = None


@st.cache_data(ttl=300)  # 5분 캐시
def get_movies_by_genre(genre: str, max_results: int = 5) -> List[Dict]:
    """
    TMDB에서 장르별로 영화를 검색합니다.
    
    Args:
        genre: 장르 이름 (한글)
        max_results: 최대 결과 수
    
    Returns:
        영화 정보 리스트
    """
    genre_id = GENRE_IDS.get(genre)
    if not genre_id:
        return []
    
    try:
        # TMDB discover API 사용 (장르별 인기 영화 검색)
        url = f"{TMDB_BASE_URL}/discover/movie"
        params = {
            'api_key': TMDB_API_KEY,
            'language': 'ko-KR',
            'sort_by': 'vote_average.desc',
            'with_genres': genre_id,
            'vote_count.gte': 1000,
            'page': 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        
        if response.status_code != 200:
            return []
        
        data = response.json()
        results = data.get('results', [])
        
        movies = []
        for movie in results[:max_results]:
            year = None
            if 'release_date' in movie and movie['release_date']:
                year = int(movie['release_date'][:4])
            
            genre_names = []
            if 'genre_ids' in movie:
                genre_names = [k for k, v in GENRE_IDS.items() if v in movie['genre_ids']]
            
            movie_info = {
                'id': movie.get('id'),
                'title': movie.get('title', 'Unknown'),
                'original_title': movie.get('original_title', ''),
                'year': year,
                'rating': round(movie.get('vote_average', 0), 1),
                'vote_count': movie.get('vote_count', 0),
                'runtime': None,
                'genres': genre_names,
                'overview': movie.get('overview', '설명 없음'),
                'poster_path': movie.get('poster_path')
            }
            movies.append(movie_info)
        
        return movies
        
    except Exception as e:
        st.error(f"오류 발생: {e}")
        return []


@st.cache_data(ttl=3600)  # 1시간 캐시
def get_movie_runtime(movie_id: int) -> Optional[int]:
    """
    선택된 영화의 런타임을 가져옵니다.
    
    Args:
        movie_id: TMDB 영화 ID
    
    Returns:
        런타임 (분) 또는 None
    """
    try:
        url = f"{TMDB_BASE_URL}/movie/{movie_id}"
        params = {
            'api_key': TMDB_API_KEY,
            'language': 'ko-KR'
        }
        
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            return data.get('runtime')
    except Exception:
        pass
    
    return None


def parse_user_input(user_input: str) -> Optional[str]:
    """
    사용자 입력에서 장르를 파싱합니다.
    
    Args:
        user_input: 사용자 입력 텍스트
    
    Returns:
        장르 이름 또는 None
    """
    user_input_lower = user_input.lower()
    
    # 장르 키워드 매핑
    genre_keywords = {
        '액션': ['액션', 'action', '액션영화', '액션 영화'],
        '코미디': ['코미디', 'comedy', '코미디영화', '코미디 영화', '웃긴', '웃음'],
        '드라마': ['드라마', 'drama', '드라마영화', '드라마 영화'],
        '공포': ['공포', 'horror', '공포영화', '공포 영화', '무서운', '스릴러'],
        'SF': ['sf', 'sci-fi', 'science fiction', '과학', 'sf영화', 'sf 영화', '공상과학']
    }
    
    for genre, keywords in genre_keywords.items():
        for keyword in keywords:
            if keyword in user_input_lower:
                return genre
    
    return None


def format_movie_response(movies: List[Dict], genre: str) -> str:
    """
    영화 목록을 챗봇 응답 형식으로 포맷팅합니다.
    
    Args:
        movies: 영화 정보 리스트
        genre: 장르 이름
    
    Returns:
        포맷팅된 응답 텍스트
    """
    if not movies:
        return f"죄송합니다. '{genre}' 장르의 영화를 찾을 수 없습니다. 다른 장르를 시도해보세요!"
    
    response = f"🎬 **{genre}** 장르의 추천 영화를 찾았습니다!\n\n"
    
    for i, movie in enumerate(movies, 1):
        title = movie.get('title', 'Unknown')
        year = movie.get('year') if movie.get('year') else 'N/A'
        rating = movie.get('rating', 0)
        
        response += f"**{i}. {title}** ({year}) ⭐ {rating}/10\n"
    
    response += f"\n총 {len(movies)}개의 영화를 추천드립니다! 🎉"
    
    return response


def display_movie_in_chat(movie: Dict):
    """챗봇 메시지 내에서 영화 정보를 표시합니다."""
    col1, col2 = st.columns([1, 2])
    
    with col1:
        # 포스터 이미지
        if movie.get('poster_path'):
            poster_url = f"{TMDB_IMAGE_BASE_URL}{movie['poster_path']}"
            st.image(poster_url, use_container_width=True)
        else:
            st.image("https://via.placeholder.com/300x450?text=No+Image", use_container_width=True)
    
    with col2:
        # 제목
        title = movie.get('title', 'Unknown')
        original = movie.get('original_title', '')
        year = movie.get('year') if movie.get('year') else 'N/A'
        
        if title != original and original:
            st.markdown(f"### {title} / {original}")
        else:
            st.markdown(f"### {title}")
        
        st.markdown(f"**개봉년도:** {year}")
        
        # 평점 및 평가 수
        rating = movie.get('rating', 0)
        vote_count = movie.get('vote_count', 0)
        st.markdown(f"⭐ **평점:** {rating}/10 ({vote_count:,}명 평가)")
        
        # 런타임
        runtime = movie.get('runtime')
        if runtime:
            st.markdown(f"⏱️ **런타임:** {runtime}분")
        
        # 장르
        if movie.get('genres'):
            genres_display = ', '.join(movie['genres'][:3])
            st.markdown(f"🎭 **장르:** {genres_display}")
        
        # 줄거리
        overview = movie.get('overview', '')
        if overview and overview != "설명 없음":
            st.markdown("📝 **줄거리:**")
            st.markdown(overview)


def _process_movie_request(genre: Optional[str], user_input: str):
    """
    영화 요청을 처리하고 응답을 생성합니다.
    
    Args:
        genre: 파싱된 장르 이름 또는 None
        user_input: 사용자 입력 텍스트
    """
    if genre:
        # 장르를 찾은 경우 영화 검색
        with st.spinner(f"'{genre}' 장르 영화를 검색하는 중..."):
            movies = get_movies_by_genre(genre, max_results=5)
            
            if movies:
                # 랜덤으로 한 영화 선택
                selected_movie = random.choice(movies)
                # 런타임 정보 가져오기
                if selected_movie.get('id') and not selected_movie.get('runtime'):
                    runtime = get_movie_runtime(selected_movie['id'])
                    selected_movie['runtime'] = runtime
                
                # 응답 텍스트 생성
                response_text = format_movie_response(movies, genre)
                st.markdown(response_text)
                
                # 영화 상세 정보 표시
                st.markdown("---")
                st.markdown("### 🎲 추천 영화 상세 정보")
                display_movie_in_chat(selected_movie)
                
                # 여러 영화가 있는 경우 목록 표시
                if len(movies) > 1:
                    st.markdown("---")
                    st.markdown("### 📋 전체 추천 영화 목록")
                    cols = st.columns(3)
                    for idx, movie in enumerate(movies):
                        with cols[idx % 3]:
                            if movie.get('poster_path'):
                                poster_url = f"{TMDB_IMAGE_BASE_URL}{movie['poster_path']}"
                                st.image(poster_url, use_container_width=True)
                            else:
                                st.image("https://via.placeholder.com/200x300?text=No+Image", use_container_width=True)
                            
                            title = movie.get('title', 'Unknown')
                            year = movie.get('year') if movie.get('year') else 'N/A'
                            rating = movie.get('rating', 0)
                            
                            st.markdown(f"**{title}** ({year})")
                            st.caption(f"⭐ {rating}/10")
                
                # 대화 기록에 저장
                assistant_message = {
                    "role": "assistant",
                    "content": response_text,
                    "movies": movies,
                    "selected_movie": selected_movie
                }
                st.session_state.messages.append(assistant_message)
            else:
                error_message = f"죄송합니다. '{genre}' 장르의 영화를 찾을 수 없습니다. 다른 장르를 시도해보세요!"
                st.error(error_message)
                
                assistant_message = {
                    "role": "assistant",
                    "content": error_message
                }
                st.session_state.messages.append(assistant_message)
    else:
        # 장르를 찾지 못한 경우
        help_message = """죄송합니다. 입력하신 내용에서 장르를 파악할 수 없습니다. 😅

다음과 같이 입력해주세요:
- "액션 영화 추천해줘"
- "코미디 영화 보고 싶어"
- "드라마 영화 추천"
- "공포 영화"
- "SF 영화 추천"

지원하는 장르: 🎬 액션, 😂 코미디, 🎭 드라마, 👻 공포, 🚀 SF"""
        st.markdown(help_message)
        
        assistant_message = {
            "role": "assistant",
            "content": help_message
        }
        st.session_state.messages.append(assistant_message)


def main():
    """메인 앱 함수"""
    # 헤더
    st.title("🎬 영화 추천 챗봇")
    st.markdown("TMDB(The Movie Database)에서 실시간으로 최신 영화 정보를 가져옵니다.")
    
    # 환영 메시지 (첫 실행 시)
    if len(st.session_state.messages) == 0:
        welcome_message = {
            "role": "assistant",
            "content": "안녕하세요! 영화 추천 챗봇입니다. 🎬\n\n어떤 장르의 영화를 보고 싶으신가요?\n\n지원하는 장르: 액션, 코미디, 드라마, 공포, SF\n\n예: '액션 영화 추천해줘' 또는 '코미디 영화 보고 싶어'"
        }
        st.session_state.messages.append(welcome_message)
    
    # 이전 대화 기록 표시
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                # 어시스턴트 메시지 처리
                content = message.get("content", "")
                movies_data = message.get("movies", [])
                selected_movie = message.get("selected_movie", None)
                
                # 텍스트 응답 표시
                if content:
                    st.markdown(content)
                
                # 영화 상세 정보 표시 (선택된 영화가 있는 경우)
                if selected_movie:
                    st.markdown("---")
                    st.markdown("### 🎲 추천 영화 상세 정보")
                    display_movie_in_chat(selected_movie)
                
                # 영화 목록 표시 (여러 영화가 있는 경우)
                if movies_data and len(movies_data) > 1:
                    st.markdown("---")
                    st.markdown("### 📋 전체 추천 영화 목록")
                    cols = st.columns(3)
                    for idx, movie in enumerate(movies_data):
                        with cols[idx % 3]:
                            if movie.get('poster_path'):
                                poster_url = f"{TMDB_IMAGE_BASE_URL}{movie['poster_path']}"
                                st.image(poster_url, use_container_width=True)
                            else:
                                st.image("https://via.placeholder.com/200x300?text=No+Image", use_container_width=True)
                            
                            title = movie.get('title', 'Unknown')
                            year = movie.get('year') if movie.get('year') else 'N/A'
                            rating = movie.get('rating', 0)
                            
                            st.markdown(f"**{title}** ({year})")
                            st.caption(f"⭐ {rating}/10")
            else:
                # 사용자 메시지 표시
                st.write(message["content"])
    
    # 대기 중인 요청 처리 (사이드바 버튼 클릭)
    if st.session_state.pending_request:
        user_input = st.session_state.pending_request
        st.session_state.pending_request = None  # 즉시 None으로 설정하여 무한 루프 방지
        
        # 사용자 메시지를 대화 기록에 추가
        user_message = {"role": "user", "content": user_input}
        st.session_state.messages.append(user_message)
        
        # 장르 파싱 및 처리
        genre = parse_user_input(user_input)
        
        # 어시스턴트 응답 생성
        with st.chat_message("assistant"):
            _process_movie_request(genre, user_input)
        # st.rerun() 제거: 버튼 클릭 시 이미 rerun이 호출되므로 불필요
    
    # 사용자 입력 받기
    if user_input := st.chat_input("영화 장르를 입력하세요 (예: 액션 영화 추천해줘)"):
        # 사용자 메시지를 대화 기록에 추가하고 표시
        user_message = {"role": "user", "content": user_input}
        st.session_state.messages.append(user_message)
        
        with st.chat_message("user"):
            st.write(user_input)
        
        # 사용자 입력에서 장르 파싱
        genre = parse_user_input(user_input)
        
        # 어시스턴트 응답 생성
        with st.chat_message("assistant"):
            _process_movie_request(genre, user_input)
    
    # 사이드바
    with st.sidebar:
        st.header("🎯 빠른 장르 선택")
        st.markdown("원하는 장르를 클릭하세요!")
        
        genre_options = {
            '액션': '🎬',
            '코미디': '😂',
            '드라마': '🎭',
            '공포': '👻',
            'SF': '🚀'
        }
        
        for genre, emoji in genre_options.items():
            if st.button(f"{emoji} {genre}", use_container_width=True, key=f"genre_{genre}"):
                # 버튼 클릭 시 요청 저장
                st.session_state.pending_request = f"{genre} 영화 추천해줘"
                st.rerun()
        
        st.markdown("---")
        
        # 대화 초기화 버튼
        if st.button("🗑️ 대화 초기화", use_container_width=True):
            st.session_state.messages = []
            st.rerun()
        
        st.markdown("---")
        st.markdown("### ℹ️ 정보")
        st.markdown("이 앱은 TMDB API를 사용하여 실시간으로 영화 정보를 가져옵니다.")




if __name__ == "__main__":
    main()
