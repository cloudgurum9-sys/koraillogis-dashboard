import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime, timedelta

# 페이지 기본 설정
st.set_page_config(page_title="코레일로지스 재무 대시보드", page_icon="🚆", layout="wide")

# --- 1. 코레일로지스 맞춤형 가상 데이터 생성 함수 ---
@st.cache_data
def generate_dummy_data():
    np.random.seed(42)
    dates = [datetime(2026, 6, 1) + timedelta(days=i) for i in range(30)]
    
    # 1. 법인카드 데이터 (물류 현장, 본사 비용 혼합)
    card_data = pd.DataFrame({
        '결제일자': np.random.choice(dates, 100),
        '부서': np.random.choice(['재무팀', '물류운영팀', '안전관리팀', '국제물류팀'], 100),
        '사용처': np.random.choice(['철도역식당', '물류창고기자재', '주유소', '심야국밥', '고급일식당', '사무용품점', '현장안전용품'], 100),
        '결제금액': np.random.randint(10000, 500000, 100),
        '결제시간': [f"{np.random.randint(0, 24):02d}:{np.random.randint(0, 59):02d}" for _ in range(100)],
        '요일': np.random.choice(['월', '화', '수', '목', '금', '토', '일'], 100)
    })
    
    # 2. ERP vs 적격증빙 대사 데이터
    erp_data = pd.DataFrame({
        '전표번호': [f"ERP2606-{i:03d}" for i in range(1, 51)],
        '계정과목': np.random.choice(['복리후생비', '소모품비', '여비교통비', '지급수수료', '운반비'], 50),
        'ERP입력금액': np.random.randint(50000, 1000000, 50),
        '거래처': np.random.choice(['(주)코레일네트웍스', '대한통운', '오피스디포', '안전제일물산'], 50)
    })
    
    # 증빙 데이터 (일부 금액 불일치 및 누락 생성)
    evidence_data = erp_data.copy()
    evidence_data['증빙확인금액'] = evidence_data['ERP입력금액']
    # 고의 오류 생성 (10% 불일치, 5% 누락)
    evidence_data.loc[0:4, '증빙확인금액'] = evidence_data['ERP입력금액'] - 10000 
    evidence_data.loc[5:7, '증빙확인금액'] = np.nan 
    
    # 3. 8주차 전표 오류 리포트 데이터
    error_data = pd.DataFrame({
        '오류유형': np.random.choice(
            ['계정과목 오분류', '증빙서류 누락', '금액 오기재', '법인카드 목적외 사용', '결재선 누락'], 
            80, p=[0.4, 0.25, 0.2, 0.1, 0.05]
        ),
        '발생주차': np.random.choice(['1주차', '2주차', '3주차', '4주차', '5주차', '6주차', '7주차'], 80)
    })
    
    return card_data, erp_data, evidence_data, error_data

card_data, erp_data, evidence_data, error_data = generate_dummy_data()

# --- 사이드바 메뉴 설정 ---
st.sidebar.title("재무회계 인턴 업무")
menu = st.sidebar.radio(
    "메뉴를 선택하세요:",
    ("1. 법인카드 이상치 탐지", "2. 더존 ERP-증빙 자동 대사", "3. 회계 오류 시각화 리포트")
)

st.sidebar.markdown("---")
st.sidebar.info("👨‍💻 **개발자**: 코레일로지스 재무팀 인턴 구민준 ")

# --- 1. 법인카드 이상치 탐지 시스템 ---
if menu == "1. 법인카드 이상치 탐지":
    st.title("💳 법인카드 지출 이상치 자동 탐지")
    st.markdown("사내 법인카드 결제 내역 중 **주말/심야 결제, 과다 지출, 부적절한 사용처**를 자동으로 필터링합니다.")
    
    col1, col2, col3 = st.columns(3)
    time_limit = col1.slider("심야결제 기준 시간", 18, 24, 22)
    amount_limit = col2.number_input("고액결제 기준 금액 (원)", min_value=100000, value=300000, step=50000)
    
    # 이상치 탐지 로직 (파이썬)
    card_data['시간(Int)'] = card_data['결제시간'].apply(lambda x: int(x.split(':')[0]))
    
    anomalies = card_data[
        (card_data['시간(Int)'] >= time_limit) | 
        (card_data['요일'].isin(['토', '일'])) |
        (card_data['결제금액'] >= amount_limit) |
        (card_data['사용처'].str.contains('주점|유흥|고급'))
    ].copy()
    
    anomalies['이상사유'] = ""
    anomalies.loc[anomalies['시간(Int)'] >= time_limit, '이상사유'] += "[심야결제] "
    anomalies.loc[anomalies['요일'].isin(['토', '일']), '이상사유'] += "[휴일결제] "
    anomalies.loc[anomalies['결제금액'] >= amount_limit, '이상사유'] += "[고액결제] "
    anomalies.loc[anomalies['사용처'].str.contains('주점|유흥|고급'), '이상사유'] += "[사용처주의] "
    
    st.error(f"🚨 총 {len(anomalies)}건의 이상 지출 내역이 발견되었습니다.")
    st.dataframe(anomalies.drop(columns=['시간(Int)']).sort_values(by='결제일자'), use_container_width=True)

# --- 2. 더존 ERP - 적격증빙 자동 대사 ---
elif menu == "2. 더존 ERP-증빙 자동 대사":
    st.title("🔄 더존 ERP vs 국세청/은행 증빙 자동 대사")
    st.markdown("더존 ERP에 입력된 전표 금액과 실제 수취한 적격증빙(세금계산서, 영수증)의 정합성을 검증합니다.")
    
    # 데이터 병합 및 대사 로직
    merged_data = pd.merge(erp_data, evidence_data[['전표번호', '증빙확인금액']], on='전표번호', how='left')
    merged_data['차액'] = merged_data['ERP입력금액'] - merged_data['증빙확인금액'].fillna(0)
    
    merged_data['검증결과'] = '일치'
    merged_data.loc[merged_data['증빙확인금액'].isna(), '검증결과'] = '증빙누락'
    merged_data.loc[(merged_data['차액'] != 0) & (merged_data['증빙확인금액'].notna()), '검증결과'] = '금액불일치'
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric(label="총 검증 전표 수", value=f"{len(merged_data)} 건")
    with col2:
        mismatch_count = len(merged_data[merged_data['검증결과'] != '일치'])
        st.metric(label="불일치 및 누락 건수", value=f"{mismatch_count} 건", delta="-요주의", delta_color="inverse")
    
    st.subheader("⚠️ 정합성 오류 내역")
    errors_only = merged_data[merged_data['검증결과'] != '일치']
    
    # 불일치 항목 강조 표시 함수
    def highlight_errors(val):
        color = '#ffcccc' if val != '일치' else ''
        return f'background-color: {color}'
    
    st.dataframe(errors_only.style.applymap(highlight_errors, subset=['검증결과']), use_container_width=True)

# --- 3. 회계 전표 오류 유형 시각화 ---
elif menu == "3. 회계 오류 시각화 리포트":
    st.title("📊 회계 전표 오류 분석 리포트")
    st.markdown("인턴 기간 동안 적발 및 수정한 전표 오류 데이터를 시각화하여 사내 회계 가이드라인 개선에 기여합니다.")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📌 주요 오류 발생 유형")
        fig1 = px.pie(error_data, names='오류유형', hole=0.4, color_discrete_sequence=px.colors.sequential.Teal)
        fig1.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig1, use_container_width=True)
        
    with col2:
        st.subheader("📈 주차별 오류 발생 추이")
        weekly_errors = error_data.groupby('발생주차').size().reset_index(name='건수')
        fig2 = px.bar(weekly_errors, x='발생주차', y='건수', text='건수', color='건수', color_continuous_scale='Blues')
        st.plotly_chart(fig2, use_container_width=True)
        
    st.info("💡 **인사이트 (가상 도출)**: '계정과목 오분류'가 가장 높은 비중을 차지하고 있습니다. 물류 하역비와 일반 운반비를 혼동하는 현업 부서의 실수가 많으므로, 관련 매뉴얼 배포가 필요합니다.")