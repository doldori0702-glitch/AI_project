"""결과 리포트 생성 모듈: output.json과 final_report.md를 생성합니다."""

import os
import json
from datetime import datetime
from typing import List, Dict, Any


def save_output_json(
    results: List[Dict[str, Any]], 
    output_path: str = "output/output.json"
) -> None:
    """
    전체 스크리닝 결과를 JSON 파일로 저장합니다.
    
    Args:
        results: 스크리닝 결과 리스트
        output_path: 저장할 파일 경로
    """
    # output 디렉토리 생성
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


def _format_budget(budget: int) -> str:
    """예산 금액을 읽기 쉬운 형태로 포맷합니다."""
    if budget >= 100000000000:  # 1000억 이상
        return f"{budget / 100000000000:.1f}조원"
    elif budget >= 100000000:  # 1억 이상
        return f"{budget / 100000000:.1f}억원"
    elif budget >= 10000000:  # 1000만 이상
        return f"{budget / 10000000:.0f}천만원"
    else:
        return f"{budget:,}원"


def _get_grade_emoji(grade: str) -> str:
    """추천 등급에 따른 이모지 반환"""
    emoji_map = {
        "적극추천": "🟢",
        "검토": "🟡",
        "패스": "🔴",
    }
    return emoji_map.get(grade, "⚪")


def save_markdown_report(
    results: List[Dict[str, Any]], 
    output_path: str = "output/final_report.md"
) -> None:
    """
    마크다운 형식의 최종 리포트를 생성합니다.
    
    Args:
        results: 스크리닝 결과 리스트
        output_path: 저장할 파일 경로
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    today = datetime.now().strftime("%Y-%m-%d")
    
    # 통계 계산
    total = len(results)
    passed = sum(1 for r in results if r.get("status") == "PASSED")
    rejected = total - passed
    
    llm_recommended = sum(1 for r in results 
                          if r.get("llm_analysis") 
                          and r["llm_analysis"].get("recommendation_grade") == "적극추천")
    llm_review = sum(1 for r in results 
                     if r.get("llm_analysis") 
                     and r["llm_analysis"].get("recommendation_grade") == "검토")
    llm_pass = sum(1 for r in results 
                   if r.get("llm_analysis") 
                   and r["llm_analysis"].get("recommendation_grade") == "패스")
    
    lines = []
    
    # 헤더
    lines.append("# 📋 공공 입찰 공고 일일 스크리닝 리포트")
    lines.append("")
    lines.append(f"생성일시: {today} | 전체 공고: {total}건 | 1차 통과: {passed}건 | 1차 탈락: {rejected}건")
    lines.append("")
    
    # 1. 전체 공고 스크리닝 요약 대시보드
    lines.append("## 1. 전체 공고 스크리닝 요약 대시보드")
    lines.append("")
    lines.append("| 공고번호 | 발주처 | 사업명 | 예산 | 마감일 | 1차 필터 상태 | 최종 추천 등급 |")
    lines.append("|:---|:---|:---|:---|:---|:---|:---:|")
    
    for r in results:
        bid_no = r.get("bid_id", "")
        title = r.get("title", "")
        # 발주처는 결과에 포함된 agency 필드 사용
        agency = r.get("agency", "-")
        
        # 예산 포맷
        budget_raw = r.get("budget", 0)
        budget_str = _format_budget(budget_raw) if budget_raw else "-"
        
        # 마감일
        deadline = r.get("deadline", "")
        
        # 1차 필터 상태
        filter_status = r.get("status", "")
        
        # 최종 추천 등급
        llm_analysis = r.get("llm_analysis")
        if llm_analysis:
            grade = llm_analysis.get("recommendation_grade", "-")
            grade_display = f"{_get_grade_emoji(grade)} {grade}"
        else:
            grade_display = "-"
        
        lines.append(f"| {bid_no} | {agency} | {title} | {budget_str} | {deadline} | {filter_status} | {grade_display} |")
    
    lines.append("")
    
    # 2. 주요 추천 공고 세부 분석 (적극추천, 검토만)
    lines.append("## 2. 주요 추천 공고 세부 분석")
    lines.append("")
    
    for r in results:
        llm_analysis = r.get("llm_analysis")
        if not llm_analysis:
            continue
        
        grade = llm_analysis.get("recommendation_grade", "")
        if grade not in ["적극추천", "검토"]:
            continue
        
        bid_id = r.get("bid_id", "")
        title = r.get("title", "")
        summary = llm_analysis.get("summary", "")
        pros = llm_analysis.get("pros", [])
        risks = llm_analysis.get("risks", [])
        citation = llm_analysis.get("citation", "")
        
        lines.append(f"### [{bid_id}] {title}")
        lines.append("")
        lines.append(f"- 추천 등급: {_get_grade_emoji(grade)} {grade}")
        lines.append(f"- 핵심 요약: {summary}")
        lines.append("")
        
        if pros:
            lines.append("- 강점:")
            for i, pro in enumerate(pros, 1):
                lines.append(f"  {i}. {pro}")
            lines.append("")
        
        if risks:
            lines.append("- 주요 리스크:")
            for i, risk in enumerate(risks, 1):
                lines.append(f"  {i}. {risk}")
            lines.append("")
        
        if citation:
            lines.append(f"- 근거 출처: `{citation}`")
            lines.append("")
        
        lines.append("---")
        lines.append("")
    
    # 3. 1차 필터 탈락 사유 요약
    lines.append("## 3. 1차 필터 탈락 공고 사유")
    lines.append("")
    lines.append("| 공고번호 | 사업명 | 탈락 사유 |")
    lines.append("|:---|:---|:---|")
    
    for r in results:
        if r.get("status") == "REJECTED":
            bid_id = r.get("bid_id", "")
            title = r.get("title", "")
            reason = r.get("filter_reason", "")
            lines.append(f"| {bid_id} | {title} | {reason} |")
    
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*본 리포트는 자동 생성된 것으로, 최종 의사결정 전 담당자 검토가 필요합니다.*")
    
    # 파일 저장
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))