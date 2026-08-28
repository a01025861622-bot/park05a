import pandas as pd
import streamlit as st
import requests
import re
import urllib3

# SSL 경고 숨기기
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 1. 앱 기본 설정
st.set_page_config(page_title="긴급재난 실시간 현황", page_icon="🚨", layout="wide")

# 🎨 트렌디한 UI/UX를 위한 커스텀 CSS 주입
custom_css = """
<style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
    
    html, body, [class*="css"] {
        font-family: 'Pretendard', sans-serif !important;
    }
    
    header {visibility: hidden;}
    
    div[data-testid="metric-container"] {
        background-color: #ffffff;
        border: 1px solid #f1f3f5;
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0 10px 20px -5px rgba(0, 0, 0, 0.05);
        transition: transform 0.2s ease;
    }
    div[data-testid="metric-container"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 15px 25px -5px rgba(0, 0, 0, 0.08);
    }
    
    section[data-testid="stSidebar"] {
        background-color: #f8f9fa;
        border-right: 1px solid #e9ecef;
    }
    
    @keyframes float {
        0% { transform: translateY(0px); }
        50% { transform: translateY(-8px); }
        100% { transform: translateY(0px); }
    }
    @keyframes pulse-soft {
        0% { transform: scale(1); }
        50% { transform: scale(1.05); }
        100% { transform: scale(1); }
    }
</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)

region_options = [
    "전국 (전체)", "서울특별시", "부산광역시", "대구광역시", "인천광역시", 
    "광주광역시", "대전광역시", "울산광역시", "세종특별자치시", "경기도", 
    "강원특별자치도", "충청북도", "충청남도", "전라북도", "전라남도", 
    "경상북도", "경상남도", "제주특별자치도"
]

if 'user_region' not in st.session_state:
    st.session_state['user_region'] = '전국 (전체)'

def classify_region(text):
    text = str(text).lower()
    if any(k in text for k in ['서울', 'seoul']): return '서울특별시'
    if any(k in text for k in ['부산', 'busan']): return '부산광역시'
    if any(k in text for k in ['대구', 'daegu']): return '대구광역시'
    if any(k in text for k in ['인천', 'incheon']): return '인천광역시'
    if any(k in text for k in ['광주', 'gwangju']): return '광주광역시'
    if any(k in text for k in ['대전', 'daejeon']): return '대전광역시'
    if any(k in text for k in ['울산', 'ulsan']): return '울산광역시'
    if any(k in text for k in ['세종', 'sejong']): return '세종특별자치시'
    if any(k in text for k in ['제주', 'jeju']): return '제주특별자치도'
    if any(k in text for k in ['경기', 'gyeonggi']): return '경기도'
    if any(k in text for k in ['강원', 'gangwon']): return '강원특별자치도'
    if any(k in text for k in ['충북', '충청북도', 'chungbuk']): return '충청북도'
    if any(k in text for k in ['충남', '충청남도', 'chungnam']): return '충청남도'
    if any(k in text for k in ['전북', '전라북도', 'jeonbuk']): return '전라북도'
    if any(k in text for k in ['전남', '전라남도', 'jeonnam']): return '전라남도'
    if any(k in text for k in ['경북', '경상북도', 'gyebuk']): return '경상북도'
    if any(k in text for k in ['경남', '경상남도', 'gyeongnam']): return '경상남도'
    return '전국 (전체)'

@st.cache_data(ttl=300)
def get_user_location_ip():
    try:
        res = requests.get('http://ip-api.com/json', timeout=3).json()
        if res.get('status') == 'success':
            return classify_region(res.get('regionName', ''))
    except Exception:
        pass
    try:
        res = requests.get('https://ipapi.co/json/', timeout=3).json()
        return classify_region(res.get('region', ''))
    except Exception:
        pass
    return "전국 (전체)"

@st.cache_data(ttl=30)
def get_realtime_data(api_key):
    url = "https://www.safetydata.go.kr/V2/api/DSSP-IF-00247"
    num_of_rows = 1000 
    params = {"serviceKey": api_key, "returnType": "json", "pageNo": "1", "numOfRows": str(num_of_rows)}
    try:
        response = requests.get(url, params=params, timeout=10, verify=False)
        if response.status_code != 200: return pd.DataFrame()
        data = response.json()
        total_count = data.get('totalCount') or data.get('total_count') or data.get('header', {}).get('totalCount') or 0
        all_rows = []
        if total_count > 0:
            last_page = max(1, (total_count + num_of_rows - 1) // num_of_rows)
            start_page = max(1, last_page - 9)
            for p in range(start_page, last_page + 1):
                params['pageNo'] = str(p)
                res = requests.get(url, params=params, timeout=10, verify=False)
                if res.status_code == 200:
                    page_rows = res.json().get('body') or res.json().get('data') or []
                    all_rows.extend(page_rows)
        else:
            all_rows = data.get('body') or data.get('data') or []
        if not all_rows: return pd.DataFrame()

        df = pd.DataFrame(all_rows)
        df.columns = [str(c).lower() for c in df.columns]
        for col in ['crt_dt', 'reg_ymd', 'create_date']:
            if col in df.columns:
                df['날짜'] = df[col]
                break
        for col in ['msg_cn', 'msg']:
            if col in df.columns:
                df['메시지내용'] = df[col]
                break
        for col in ['rcptn_rgn_nm', 'location_name']:
            if col in df.columns:
                df['원본지역'] = df[col]
                df['지역'] = df[col]
                break
        final_cols = [c for c in ['날짜', '원본지역', '지역', '메시지내용'] if c in df.columns]
        df = df[final_cols].drop_duplicates()
        if '날짜' in df.columns:
            df['날짜'] = pd.to_datetime(df['날짜'], errors='coerce')
            now = pd.Timestamp.now()
            df = df[df['날짜'] >= (now - pd.Timedelta(days=30))]
            df = df.sort_values(by='날짜', ascending=False).reset_index(drop=True)
        return df
    except Exception as e:
        return pd.DataFrame()

def extract_summary_keyword(msg):
    msg_str = str(msg)
    rules = [
        (r'단수|수도공사|식수|상수도|하수도|누수|배수', '단수/수도'),
        (r'정전|전력|송전|배전|전기공사|전력복구', '정전/전력'),
        (r'통제|우회|교통|정체|사고|선로|차선|도로통제|차량통제', '교통/통제'),
        (r'대피|침수위험|산사태|붕괴|급경사|토사|위험지역', '대피권고'),
        (r'가스|누출|폭발|화학|유독물질', '가스/화학'),
        (r'훈련|민방위|경보훈련|재난대비|대피훈련', '재난훈련'),
        (r'감염|코로나|방역|독감|식중독|전염병', '감염/방역'),
        (r'공사|발파|굴착|보수공사|작업안내', '공사/발파'),
        (r'악취|오염|폐수|방사능|수질|매립장', '환경/오염'),
        (r'주차|차량견인|행사|축제|집회', '행사/주차'),
        (r'낙석|지반|균열|시설물점검', '시설위험'),
        (r'산불|화재|소방|입산통제', '화재/산불')
    ]
    for pattern, tag in rules:
        if re.search(pattern, msg_str): return tag
    clean_msg = re.sub(r'\[.*?\]|\(.*?\)', '', msg_str)
    stopwords = {'오늘', '내일', '현재', '안내', '관련', '발생', '알림', '발효', '해제', '바랍니다', '유의', '주의', '협조', '시행', '실시', '시청', '구청', '군청', '도청', '경찰청', '본부', '한국', '공사', '센터', '상황', '시간', '기준', '내용', '위해', '따라', '의해', '통해', '지역', '주민', '인근', '확인', '이용', '우회', '자제', '지속', '문의', '사항', '등록', '일부', '전체', '지정', '미지정', '안전'}
    words = re.findall(r'[가-힣a-zA-Z0-9]+', clean_msg)
    meaningful = [w for w in words if w not in stopwords and len(w) >= 2]
    if meaningful: return f"안내({meaningful[0]})"
    return '일반안내'

def get_sample_data():
    now = pd.Timestamp.now()
    msgs = [
        '[서울특별시청] 집중호우 경보 발효. 침수 위험지역 대피 바랍니다.', 
        '[제주도청] 제주 산간 강풍 및 호우주의보 발효. 등산객 안전 유의.', 
        '[강원도청] 건조경보 발효. 산불 등 화재 예방에 각별히 유의바랍니다.', 
        '[경기도청] 안산 단수 안내. 배관 공사로 14시부터 단수됩니다.'
    ]
    return pd.DataFrame({'날짜': [now - pd.Timedelta(hours=i*3) for i in range(len(msgs))], '메시지내용': msgs, '원본지역': ['샘플지역']*len(msgs)})

# 2. 사이드바 UI
with st.sidebar:
    st.markdown("<h2 style='font-weight: 700; color: #1e293b; margin-bottom: 0;'>재난 데이터 센터</h2>", unsafe_allow_html=True)
    st.markdown("<p style='color: #64748b; font-size: 14px; margin-bottom: 30px;'>대한민국 실시간 안전 알림</p>", unsafe_allow_html=True)
    
    st.markdown("**고정 지역 설정**")
    st.caption("선택한 지역을 기본 데이터 조회 지역으로 고정합니다.")
    current_saved_idx = region_options.index(st.session_state['user_region']) if st.session_state['user_region'] in region_options else 0
    new_user_region = st.selectbox("고정 지역을 선택하세요.", region_options, index=current_saved_idx, label_visibility="collapsed")
    st.session_state['user_region'] = new_user_region
    
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("데이터 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# 3. 데이터 로드
API_KEY = "15N6YQO66BBB4GSJ"
raw_df = get_realtime_data(API_KEY)
is_live = not raw_df.empty
df_base = raw_df if is_live else get_sample_data()
msg_col = '메시지내용'

if '지역' not in df_base.columns:
    df_base['지역'] = df_base[msg_col].astype(str).str.extract(r'\[(.*?)\]')
df_base['지역'] = df_base['지역'].apply(classify_region)

icons = {"폭우": "💧", "폭염": "🔆", "지진": "⛰️", "태풍": "🌀", "대설/한파": "❄️", "화재/산불": "🔥", "미세먼지": "🌫️", "기타": "⚠️"}

# 4. 메인 화면 헤더
st.markdown("<h1 style='font-weight: 800; color: #0f172a; font-size: 32px;'>🚨 긴급재난 실시간 현황</h1>", unsafe_allow_html=True)
st.markdown("<p style='color: #64748b; font-size: 15px; margin-bottom: 2rem;'>공공데이터포털(API) 기반 최신 재난문자 수신 현황을 분석합니다.</p>", unsafe_allow_html=True)

if not is_live: 
    st.warning("현재 실시간 통신이 원활하지 않아 샘플 데이터를 표시합니다.")

filter_col1, filter_col2, filter_col3 = st.columns([2, 2, 1])
with filter_col1:
    period_type = st.selectbox("조회 기간", ["최근 1개월 (30일)", "최근 1주일 (7일)", "최근 2주일 (14일)"], index=0)
with filter_col2:
    current_idx = region_options.index(st.session_state['user_region']) if st.session_state['user_region'] in region_options else 0
    selected_region = st.selectbox("데이터 조회 지역", region_options, index=current_idx)
    st.session_state['user_region'] = selected_region
with filter_col3:
    st.markdown("<div style='margin-top: 28px;'></div>", unsafe_allow_html=True)
    if st.button("현재 위치 감지", use_container_width=True):
        detected = get_user_location_ip()
        st.session_state['user_region'] = detected
        st.rerun()

df = df_base.copy()
now = pd.Timestamp.now()
if "7일" in period_type: df = df[df['날짜'] >= (now - pd.Timedelta(days=7))]
elif "14일" in period_type: df = df[df['날짜'] >= (now - pd.Timedelta(days=14))]
else: df = df[df['날짜'] >= (now - pd.Timedelta(days=30))]

if selected_region != "전국 (전체)": df = df[df['지역'] == selected_region]

df['재난유형'] = '기타'
df.loc[df[msg_col].astype(str).str.contains('호우|비|침수|폭우|강우량', na=False), '재난유형'] = '폭우'
df.loc[df[msg_col].astype(str).str.contains('폭염|더위|온열', na=False), '재난유형'] = '폭염'
df.loc[df[msg_col].astype(str).str.contains('태풍|강풍', na=False), '재난유형'] = '태풍'
df.loc[df[msg_col].astype(str).str.contains('지진|여진', na=False), '재난유형'] = '지진'
df.loc[df[msg_col].astype(str).str.contains('대설|한파|눈|동파|결빙|추위|블랙아이스', na=False), '재난유형'] = '대설/한파'
df.loc[df[msg_col].astype(str).str.contains('화재|산불|건조|연기', na=False), '재난유형'] = '화재/산불'
df.loc[df[msg_col].astype(str).str.contains('미세먼지|황사|초미세먼지', na=False), '재난유형'] = '미세먼지'
df = df[~df[msg_col].astype(str).str.contains('실종|배회|목격|찾습니다', na=False)]

disaster_counts = df['재난유형'].value_counts()

st.markdown("<br>", unsafe_allow_html=True)

if not disaster_counts.empty:
    most_frequent = disaster_counts.index[0]
    max_count = disaster_counts.iloc[0]
    
    col_metric1, col_metric2, col_metric3 = st.columns(3)
    with col_metric1:
        st.metric(label="분석 대상 지역", value=selected_region)
    with col_metric2:
        st.metric(label="가장 빈번한 재난", value=most_frequent, delta=f"비중 {(max_count/len(df)*100):.1f}%", delta_color="off")
    with col_metric3:
        st.metric(label="총 수신 건수", value=f"{len(df)}건")
    
    st.markdown("<br><h3 style='font-size: 20px; color: #334155; font-weight: 600; margin-bottom: -10px;'>재난 발생 빈도 시각화</h3>", unsafe_allow_html=True)
    
    max_val = disaster_counts.max()
    bubbles_html = "<div style='display: flex; justify-content: center; align-items: flex-end; padding: 50px 20px; background-color: #ffffff; border: 1px solid #f1f3f5; border-radius: 20px; flex-wrap: wrap; gap: 40px; box-shadow: inset 0 2px 4px 0 rgba(0,0,0,0.02);'>"
    
    for disaster, count in disaster_counts.items():
        ratio = count / max_val if max_val > 0 else 0
        size = 80 + int(ratio * 100) 
        font_size = 30 + int(ratio * 25)
        
        container_width = max(120, size + 20) 
        
        if disaster == most_frequent:
            bg_style = "background: linear-gradient(135deg, #ff6b6b 0%, #ff8e8b 100%); color: white; box-shadow: 0 10px 25px -5px rgba(255, 107, 107, 0.4);"
            text_color = "#e11d48"
            anim = "animation: pulse-soft 3s infinite ease-in-out;"
        else:
            bg_style = "background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%); color: #475569; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);"
            text_color = "#64748b"
            anim = "animation: float 4s infinite ease-in-out;"
            
        icon = icons.get(disaster, '⚠️')
        
        bubbles_html += f"<div style='display: flex; flex-direction: column; align-items: center; width: {container_width}px;'><div style='width: {size}px; height: {size}px; {bg_style} border-radius: 50%; display: flex; justify-content: center; align-items: center; font-size: {font_size}px; transition: all 0.3s ease; margin-bottom: 16px; {anim}'>{icon}</div><strong style='font-size: 16px; color: #1e293b; letter-spacing: -0.5px;'>{disaster}</strong><span style='font-size: 14px; color: {text_color}; font-weight: 600;'>{count}건</span></div>"
        
    bubbles_html += "</div>"
    st.markdown(bubbles_html, unsafe_allow_html=True)

    gita_df = df[df['재난유형'] == '기타'].copy()
    if not gita_df.empty:
        gita_df['핵심키워드'] = gita_df[msg_col].apply(extract_summary_keyword)
        st.markdown("<br>", unsafe_allow_html=True) 
        
        with st.expander("📌 기타 재난/안내 상세 내용 (단수, 교통통제, 공사 등)"):
            st.dataframe(
                gita_df[['날짜', '지역', '핵심키워드', '메시지내용']].sort_values(by='날짜', ascending=False).reset_index(drop=True), 
                use_container_width=True,
                hide_index=True
            )
else:
    st.info(f"조회 기간 내 {selected_region} 지역의 수신 내역이 없습니다.")