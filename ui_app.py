"""Streamlit UI for 공공 입찰공고 자동 스크리너"""
import streamlit as st
import json
import os
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# 프로젝트 루트 경로 추가
sys.path.insert(0, str(Path(__file__).parent))

from src.loader import get_data_dir, load_company_profile, load_manifest, load_bid_markdown
from src.filter import evaluate_hard_rules
from src.llm import analyze_bid_qualification
from src.reporter import save_output_json, save_markdown_report

# 페이지 설정
st.set_page_config(
    page_title="공공 입찰공고 자동 스크리너",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 커스텀 CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f2937;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #6b7280;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: white;
        padding: 1rem;
        border-radius: 0.5rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    }
    .grade-적극추천 { color: #059669; font-weight: bold; }
    .grade-검토 { color: #d97706; font-weight: bold; }
    .grade-패스 { color: #dc2626; font-weight: bold; }
    .grade-PASSED { color: #059669; font-weight: bold; }
    .grade-REJECTED { color: #dc2626; font-weight: bold; }
    .stDataFrame { font-size: 0.9rem; }
</style>
""", unsafe_allow_html=True)

@st.cache_data
def load_data():
    """데이터 로드 (캐싱)"""
    data_dir = get_data_dir()
    company = load_company_profile(data_dir)
    bids = load_manifest(data_dir)
    return data_dir, company, bids

@st.cache_data
def load_results():
    """결과 파일 로드"""
    output_path = "output/output.json"
    if os.path.exists(output_path):
        with open(output_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def run_pipeline(ref_date: str = "2025-08-01", progress_callback=None):
    """파이프라인 실행"""
    data_dir = get_data_dir()
    company = load_company_profile(data_dir)
    bids = load_manifest(data_dir)
    
    results = []
    total = len(bids)
    
    for i, bid in enumerate(bids):
        if progress_callback:
            progress_callback(i / total, f"처리 중: {bid.get('bid_no')} - {bid.get('title')}")
        
        bid_no = bid.get("bid_no", f"UNKNOWN-{i}")
        title = bid.get("title", "제목 없음")
        
        try:
            passed, reason = evaluate_hard_rules(bid, company, ref_date)
            
            result = {
                "bid_id": bid_no,
                "title": title,
                "agency": bid.get("agency", ""),
                "budget": bid.get("budget", 0),
                "deadline": bid.get("bid_date", ""),
                "status": "PASSED" if passed else "REJECTED",
                "filter_reason": reason,
                "llm_analysis": None
            }
            
            if not passed:
                results.append(result)
                continue
            
            # LLM 평가
            try:
                bid_md = load_bid_markdown(bid_no, data_dir)
                if not bid_md:
                    bid_md = load_bid_markdown(title, data_dir)
                
                if not bid_md:
                    bid_md = f"공고번호: {bid_no}\n공고명: {title}\n발주기관: {bid.get('agency', '')}\n사업분류: {bid.get('category', '')}\n예산: {bid.get('budget', 0)}원\n자격요건: {bid.get('qualifications', [])}"
                
                llm_result = analyze_bid_qualification(bid, bid_md, company)
                result["llm_analysis"] = llm_result
            except Exception as e:
                result["llm_analysis"] = {
                    "recommendation_grade": "검토",
                    "summary": f"LLM 평가 중 오류 발생: {str(e)}",
                    "pros": [],
                    "risks": ["LLM 평가 오류"],
                    "citation": f"bid_meta/manifest.json {bid_no}, company_profile.json"
                }
            
            results.append(result)
            
        except Exception as e:
            results.append({
                "bid_id": bid_no,
                "title": title,
                "agency": bid.get("agency", ""),
                "budget": bid.get("budget", 0),
                "deadline": bid.get("bid_date", ""),
                "status": "REJECTED",
                "filter_reason": f"ERROR: {str(e)}",
                "llm_analysis": None
            })
    
    if progress_callback:
        progress_callback(1.0, "리포트 생성 중...")
    
    save_output_json(results)
    save_markdown_report(results)
    
    return results

def format_budget(budget):
    """예산 포맷팅"""
    if budget >= 100000000000:
        return f"{budget / 100000000000:.1f}조원"
    elif budget >= 100000000:
        return f"{budget / 100000000:.1f}억원"
    elif budget >= 10000000:
        return f"{budget / 10000000:.0f}천만원"
    else:
        return f"{budget:,}원"

def get_grade_emoji(grade):
    """등급 이모지"""
    emoji_map = {
        "적극추천": "🟢",
        "검토": "🟡",
        "패스": "🔴",
    }
    return emoji_map.get(grade, "⚪")

def main():
    # 헤더
    st.markdown('<div class="main-header">📋 공공 입찰공고 자동 스크리너</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">1차 룰 기반 필터링 + 2차 LLM 정성 평가 파이프라인</div>', unsafe_allow_html=True)
    
    # 사이드바
    with st.sidebar:
        st.header("⚙️ 설정")
        
        # 기준일 설정
        ref_date = st.date_input(
            "기준일 (마감일 비교용)",
            value=datetime(2025, 8, 1),
            format="YYYY-MM-DD"
        ).strftime("%Y-%m-%d")
        
        st.divider()
        
        # 파이프라인 실행 버튼
        if st.button("🚀 파이프라인 실행", type="primary", width='stretch'):
            with st.spinner("파이프라인 실행 중..."):
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                def update_progress(progress, message):
                    progress_bar.progress(progress)
                    status_text.text(message)
                
                try:
                    results = run_pipeline(ref_date, update_progress)
                    st.success(f"완료! {len(results)}건 처리됨")
                    st.cache_data.clear()
                    st.rerun()
                except Exception as e:
                    st.error(f"오류 발생: {e}")
        
        st.divider()
        
        # 데이터 정보
        st.header("📊 데이터 현황")
        data_dir, company, bids = load_data()
        st.metric("데이터 경로", data_dir.split("/")[-1])
        st.metric("회사명", company.get("company_name", "Unknown"))
        st.metric("공고 수", len(bids))
        st.metric("최소 예산", f"{company.get('min_project_amount', 0)/1e8:.0f}억원")
        
        st.divider()
        
        # 필터 통계 (결과가 있는 경우)
        results = load_results()
        if results:
            passed = sum(1 for r in results if r["status"] == "PASSED")
            rejected = sum(1 for r in results if r["status"] == "REJECTED")
            st.metric("1차 통과", passed)
            st.metric("1차 탈락", rejected)
            
            llm_grades = {}
            for r in results:
                if r.get("llm_analysis"):
                    grade = r["llm_analysis"].get("recommendation_grade", "검토")
                    llm_grades[grade] = llm_grades.get(grade, 0) + 1
            
            for grade, count in llm_grades.items():
                st.metric(f"LLM {grade}", count)
    
    # 메인 컨텐츠
    results = load_results()
    
    if not results:
        st.info("👈 사이드바에서 **파이프라인 실행** 버튼을 눌러 분석을 시작하세요.")
        return
    
    # 탭 구성
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 대시보드", 
        "📋 전체 결과", 
        "🎯 추천 공고 상세", 
        "📈 통계 분석",
        "📄 원본 데이터"
    ])
    
    # 탭 1: 대시보드
    with tab1:
        st.subheader("전체 공고 스크리닝 요약")
        
        # 요약 메트릭
        col1, col2, col3, col4 = st.columns(4)
        total = len(results)
        passed = sum(1 for r in results if r["status"] == "PASSED")
        rejected = total - passed
        active_recommended = sum(1 for r in results if r.get("llm_analysis") and r["llm_analysis"].get("recommendation_grade") == "적극추천")
        
        col1.metric("전체 공고", total)
        col2.metric("1차 통과", passed, delta=f"{passed/total*100:.0f}%")
        col3.metric("1차 탈락", rejected, delta=f"{rejected/total*100:.0f}%")
        col4.metric("적극추천", active_recommended, delta=f"{active_recommended/passed*100:.0f}% of passed" if passed else "0%")
        
        st.divider()
        
        # 테이블 데이터 준비
        table_data = []
        for r in results:
            llm = r.get("llm_analysis")
            grade = llm.get("recommendation_grade", "-") if llm else "-"
            emoji = get_grade_emoji(grade) if llm else ""
            
            table_data.append({
                "공고번호": r["bid_id"],
                "발주처": r["agency"],
                "사업명": r["title"][:40] + "..." if len(r["title"]) > 40 else r["title"],
                "예산": format_budget(r["budget"]),
                "마감일": r["deadline"],
                "1차 필터": r["status"],
                "최종 등급": f"{emoji} {grade}" if llm else "-",
                "탈락사유": r["filter_reason"] if r["status"] == "REJECTED" else ""
            })
        
        df = pd.DataFrame(table_data)
        
        # 스타일링
        def style_status(val):
            if val == "PASSED":
                return "background-color: #d1fae5; color: #065f46; font-weight: bold;"
            elif val == "REJECTED":
                return "background-color: #fee2e2; color: #991b1b; font-weight: bold;"
            return ""
        
        def style_grade(val):
            if "적극추천" in val:
                return "background-color: #d1fae5; color: #065f46; font-weight: bold;"
            elif "검토" in val:
                return "background-color: #fef3c7; color: #92400e; font-weight: bold;"
            elif "패스" in val:
                return "background-color: #fee2e2; color: #991b1b; font-weight: bold;"
            return ""
        
        styled_df = df.style.map(style_status, subset=["1차 필터"]).map(style_grade, subset=["최종 등급"])
        st.dataframe(styled_df, width='stretch', height=600)
    
    # 탭 2: 전체 결과
    with tab2:
        st.subheader("전체 공고 상세 결과")
        
        # 필터
        col1, col2, col3 = st.columns(3)
        status_filter = col1.multiselect("1차 필터 상태", ["PASSED", "REJECTED"], default=["PASSED", "REJECTED"])
        grade_filter = col2.multiselect("LLM 등급", ["적극추천", "검토", "패스"], default=["적극추천", "검토", "패스"])
        search = col3.text_input("검색 (공고번호/사업명/발주처)")
        
        filtered_results = results
        if status_filter:
            filtered_results = [r for r in filtered_results if r["status"] in status_filter]
        if grade_filter:
            filtered_results = [r for r in filtered_results 
                              if not r.get("llm_analysis") or r["llm_analysis"].get("recommendation_grade") in grade_filter]
        if search:
            search_lower = search.lower()
            filtered_results = [r for r in filtered_results 
                              if search_lower in r["bid_id"].lower() 
                              or search_lower in r["title"].lower()
                              or search_lower in r["agency"].lower()]
        
        for r in filtered_results:
            with st.expander(f"{r['bid_id']} | {r['title']} | {r['agency']} | {format_budget(r['budget'])} | {r['status']}"):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.write(f"**발주처:** {r['agency']}")
                    st.write(f"**예산:** {format_budget(r['budget'])}")
                    st.write(f"**마감일:** {r['deadline']}")
                    st.write(f"**1차 필터:** `{r['status']}` - {r['filter_reason']}")
                
                with col2:
                    llm = r.get("llm_analysis")
                    if llm:
                        grade = llm.get("recommendation_grade", "-")
                        emoji = get_grade_emoji(grade)
                        st.markdown(f"**최종 등급:** {emoji} **{grade}**")
                        st.write(f"**요약:** {llm.get('summary', '')}")
                    else:
                        st.write("**최종 등급:** - (LLM 평가 안 함)")
                
                if llm:
                    st.divider()
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write("**강점:**")
                        for pro in llm.get("pros", []):
                            st.write(f"  ✓ {pro}")
                    with col2:
                        st.write("**리스크:**")
                        for risk in llm.get("risks", []):
                            st.write(f"  ⚠ {risk}")
                    st.write(f"**근거:** {llm.get('citation', '')}")
    
    # 탭 3: 추천 공고 상세
    with tab3:
        st.subheader("주요 추천 공고 세부 분석 (적극추천/검토)")
        
        recommended = [r for r in results if r.get("llm_analysis") and r["llm_analysis"].get("recommendation_grade") in ["적극추천", "검토"]]
        
        if not recommended:
            st.info("추천 등급(적극추천/검토)인 공고가 없습니다.")
        else:
            for r in recommended:
                llm = r["llm_analysis"]
                grade = llm.get("recommendation_grade", "")
                emoji = get_grade_emoji(grade)
                
                with st.container():
                    st.markdown(f"### {emoji} [{r['bid_id']}] {r['title']}")
                    st.markdown(f"**추천 등급:** {emoji} **{grade}**")
                    st.markdown(f"**핵심 요약:** {llm.get('summary', '')}")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown("**강점:**")
                        for i, pro in enumerate(llm.get("pros", []), 1):
                            st.markdown(f"{i}. {pro}")
                    with col2:
                        st.markdown("**주요 리스크:**")
                        for i, risk in enumerate(llm.get("risks", []), 1):
                            st.markdown(f"{i}. {risk}")
                    
                    st.markdown(f"**근거 출처:** `{llm.get('citation', '')}`")
                    st.divider()
    
    # 탭 4: 통계 분석
    with tab4:
        st.subheader("통계 분석 및 시각화")
        
        # 1차 필터 결과 파이 차트
        col1, col2 = st.columns(2)
        
        with col1:
            filter_counts = pd.DataFrame({
                "상태": ["PASSED", "REJECTED"],
                "건수": [passed, rejected]
            })
            fig = px.pie(filter_counts, values="건수", names="상태", 
                        title="1차 필터링 결과 분포",
                        color="상태",
                        color_discrete_map={"PASSED": "#10b981", "REJECTED": "#ef4444"})
            st.plotly_chart(fig, width='stretch')
        
        with col2:
            llm_grades = {}
            for r in results:
                if r.get("llm_analysis"):
                    grade = r["llm_analysis"].get("recommendation_grade", "검토")
                    llm_grades[grade] = llm_grades.get(grade, 0) + 1
            
            if llm_grades:
                grade_df = pd.DataFrame({
                    "등급": list(llm_grades.keys()),
                    "건수": list(llm_grades.values())
                })
                fig = px.pie(grade_df, values="건수", names="등급",
                            title="LLM 추천 등급 분포 (통과건만)",
                            color="등급",
                            color_discrete_map={"적극추천": "#10b981", "검토": "#f59e0b", "패스": "#ef4444"})
                st.plotly_chart(fig, width='stretch')
        
        # 예산별 분포
        st.subheader("예산 규모별 분포")
        budget_data = []
        for r in results:
            budget_data.append({
                "공고번호": r["bid_id"],
                "사업명": r["title"][:30],
                "예산(억)": r["budget"] / 1e8,
                "상태": r["status"],
                "등급": r.get("llm_analysis", {}).get("recommendation_grade", "-") if r.get("llm_analysis") else "-"
            })
        
        budget_df = pd.DataFrame(budget_data)
        fig = px.bar(budget_df.sort_values("예산(억)", ascending=True), 
                    x="예산(억)", y="사업명", color="상태",
                    orientation="h", title="공고별 예산 규모",
                    color_discrete_map={"PASSED": "#10b981", "REJECTED": "#ef4444"},
                    height=600)
        st.plotly_chart(fig, width='stretch')
        
        # 카테고리별 분석 (manifest에서 가져오기)
        st.subheader("사업 분류별 현황")
        data_dir, company, bids = load_data()
        cat_data = []
        for bid in bids:
            cat_data.append({
                "분류": bid.get("category", "기타"),
                "예산(억)": bid.get("budget", 0) / 1e8,
                "공고수": 1
            })
        cat_df = pd.DataFrame(cat_data)
        cat_summary = cat_df.groupby("분류").agg({"예산(억)": "sum", "공고수": "count"}).reset_index()
        
        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(cat_summary, x="분류", y="공고수", title="분류별 공고 수", text="공고수")
            st.plotly_chart(fig, width='stretch')
        with col2:
            fig = px.bar(cat_summary, x="분류", y="예산(억)", title="분류별 총 예산 (억원)", text="예산(억)")
            st.plotly_chart(fig, width='stretch')
    
    # 탭 5: 원본 데이터
    with tab5:
        st.subheader("원본 데이터 확인")
        
        subtab1, subtab2, subtab3 = st.tabs(["회사 프로필", "공고 메타데이터", "결과 JSON"])
        
        with subtab1:
            st.json(company)
        
        with subtab2:
            # 검색 가능한 테이블
            bid_df = pd.DataFrame([{
                "공고번호": b["bid_no"],
                "사업명": b["title"],
                "분류": b["category"],
                "발주처": b["agency"],
                "예산(억)": b["budget"] / 1e8,
                "마감일": b["bid_date"],
                "기간(개월)": b["duration_months"]
            } for b in bids])
            st.dataframe(bid_df, width='stretch', height=500)
        
        with subtab3:
            st.json(results)

if __name__ == "__main__":
    main()