"""메인 파이프라인: 데이터 로드 → 1차 필터링 → LLM 평가 → 리포트 생성"""

import sys
import os
from datetime import datetime
from typing import List, Dict, Any

# 프로젝트 루트를 경로에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.loader import get_data_dir, load_company_profile, load_manifest, load_bid_markdown
from src.filter import evaluate_hard_rules
from src.llm import analyze_bid_qualification
from src.reporter import save_output_json, save_markdown_report


def main(ref_date: str = "2025-08-01") -> List[Dict[str, Any]]:
    """
    전체 파이프라인을 실행합니다.
    
    Args:
        ref_date: 기준 날짜 (YYYY-MM-DD)
    
    Returns:
        전체 스크리닝 결과 리스트
    """
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 파이프라인 시작 (기준일: {ref_date})")
    
    # 1. 데이터 로드
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 데이터 로드 중...")
    data_dir = get_data_dir()
    print(f"  - 데이터 경로: {data_dir}")
    
    try:
        company = load_company_profile(data_dir)
        print(f"  - 회사 프로필 로드 완료: {company.get('company_name', 'Unknown')}")
    except Exception as e:
        print(f"  - [ERROR] 회사 프로필 로드 실패: {e}")
        return []
    
    try:
        bids = load_manifest(data_dir)
        print(f"  - 공고 메타데이터 로드 완료: {len(bids)}건")
    except Exception as e:
        print(f"  - [ERROR] 매니페스트 로드 실패: {e}")
        return []
    
    # 2. 1차 하드 필터링 + LLM 평가
    results = []
    
    for i, bid in enumerate(bids, 1):
        bid_no = bid.get("bid_no", f"UNKNOWN-{i}")
        title = bid.get("title", "제목 없음")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] [{i}/{len(bids)}] 처리 중: {bid_no} - {title}")
        
        try:
            # 1차 필터링
            passed, reason = evaluate_hard_rules(bid, company, ref_date)
            
            # 기본 결과 구성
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
                print(f"  - 1차 필터링 탈락: {reason}")
                results.append(result)
                continue
            
            print(f"  - 1차 필터링 통과")
            
            # 2차 LLM 평가 (통과한 경우만)
            try:
                bid_md = load_bid_markdown(bid_no, data_dir)
                if not bid_md:
                    # 제목으로 대체 시도
                    bid_md = load_bid_markdown(title, data_dir)
                
                if not bid_md:
                    print(f"  - [WARN] 공고문 본문 없음, 메타데이터만으로 평가 시도")
                    bid_md = f"공고번호: {bid_no}\n공고명: {title}\n발주기관: {bid.get('agency', '')}\n사업분류: {bid.get('category', '')}\n예산: {bid.get('budget', 0)}원\n자격요건: {bid.get('qualifications', [])}"
                
                llm_result = analyze_bid_qualification(bid, bid_md, company)
                result["llm_analysis"] = llm_result
                
                grade = llm_result.get("recommendation_grade", "검토")
                print(f"  - LLM 평가 완료: {grade}")
                
            except Exception as e:
                print(f"  - [ERROR] LLM 평가 실패: {e}")
                result["llm_analysis"] = {
                    "recommendation_grade": "검토",
                    "summary": f"LLM 평가 중 오류 발생: {str(e)}",
                    "pros": [],
                    "risks": ["LLM 평가 오류"],
                    "citation": f"bid_meta/manifest.json {bid_no}, company_profile.json"
                }
            
            results.append(result)
            
        except Exception as e:
            print(f"  - [ERROR] 공고 처리 중 예외 발생: {e}")
            # 에러가 나도 결과에 포함 (REJECTED로 처리)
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
    
    # 3. 리포트 생성
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 리포트 생성 중...")
    
    try:
        save_output_json(results)
        print(f"  - output/output.json 저장 완료")
    except Exception as e:
        print(f"  - [ERROR] JSON 저장 실패: {e}")
    
    try:
        save_markdown_report(results)
        print(f"  - output/final_report.md 저장 완료")
    except Exception as e:
        print(f"  - [ERROR] 마크다운 저장 실패: {e}")
    
    # 요약 출력
    passed_count = sum(1 for r in results if r["status"] == "PASSED")
    rejected_count = sum(1 for r in results if r["status"] == "REJECTED")
    llm_grades = {}
    for r in results:
        if r.get("llm_analysis"):
            grade = r["llm_analysis"].get("recommendation_grade", "검토")
            llm_grades[grade] = llm_grades.get(grade, 0) + 1
    
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 파이프라인 완료")
    print(f"  - 전체: {len(results)}건")
    print(f"  - 1차 통과: {passed_count}건, 탈락: {rejected_count}건")
    print(f"  - LLM 등급 분포: {llm_grades}")
    
    return results


if __name__ == "__main__":
    main()