"""룰 기반 1차 하드 필터링 모듈: 마감일, 예산, 자격 요건을 엄격히 대조합니다."""

from datetime import datetime
from typing import Dict, List, Tuple, Any


# 카테고리별 필요 면허 키워드 매핑
CATEGORY_LICENSE_MAP = {
    "정보화사업": [
        "소프트웨어사업",
        "전자계산조직응용사업",
        "정보통신공사업",
        "정보처리시스템설계",
        "일반소프트웨어개발사업",
    ],
    "연구개발사업": [
        "소프트웨어사업",
        "전자계산조직응용사업",
        "정보처리시스템설계",
        "기업부설연구소",
        "연구개발",
    ],
    "시설공사": [
        "건설업(토목공사)",
        "건설업(건축공사)",
        "건설업(전기공사)",
        "종합건설업",
        "토목",
        "건축",
    ],
    "용역": [
        "소프트웨어사업",
        "전자계산조직응용사업",
        "정보보호관리체계",
        "ISMS",
        "정보통신공사업",
    ],
    "물품구매": [
        "나라장터",
        "물품등록",
        "직접생산",
        "제조",
    ],
}


def _parse_date(date_str: str) -> datetime:
    """YYYY-MM-DD 형식의 날짜 문자열을 datetime 객체로 파싱합니다."""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        # 다양한 날짜 형식 시도
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"]:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        raise ValueError(f"날짜 형식을 파싱할 수 없습니다: {date_str}")


def _get_company_license_names(company: Dict[str, Any]) -> List[str]:
    """회사 프로필에서 면허명 리스트를 추출합니다."""
    licenses = company.get("licenses", [])
    names = []
    for lic in licenses:
        if isinstance(lic, dict):
            name = lic.get("name", "")
            if name:
                names.append(name)
        elif isinstance(lic, str):
            names.append(lic)
    return names


def _check_license_match(bid: Dict[str, Any], company: Dict[str, Any]) -> bool:
    """
    공고의 카테고리/자격요건과 회사의 면허를 대조하여 매칭 여부를 반환합니다.
    """
    category = bid.get("category", "")
    company_licenses = _get_company_license_names(company)
    
    # 카테고리별 필수 면허 키워드 가져오기
    required_keywords = CATEGORY_LICENSE_MAP.get(category, [])
    
    if not required_keywords:
        # 매핑이 없으면 자격요건 텍스트에서 키워드 추출 시도
        qualifications = bid.get("qualifications", [])
        qual_text = " ".join(qualifications) if isinstance(qualifications, list) else str(qualifications)
        required_keywords = [qual_text] if qual_text else []
    
    # 회사 면허명에서 키워드 매칭 확인
    for company_lic in company_licenses:
        for keyword in required_keywords:
            if keyword in company_lic:
                return True
    
    # 자격요건 텍스트에서도 추가 확인
    qualifications = bid.get("qualifications", [])
    if isinstance(qualifications, list):
        qual_text = " ".join(qualifications)
        for company_lic in company_licenses:
            # 면허명의 주요 키워드가 자격요건에 포함되는지 확인
            lic_keywords = company_lic.replace("업", "").replace("사업", "").replace("인증", "").split()
            for kw in lic_keywords:
                if len(kw) > 1 and kw in qual_text:
                    return True
    
    return False


def evaluate_hard_rules(
    bid: Dict[str, Any], 
    company: Dict[str, Any], 
    ref_date: str = "2026-08-05"
) -> Tuple[bool, str]:
    """
    1차 하드 필터링 규칙을 순서대로 검증합니다.
    
    Args:
        bid: 공고 메타데이터 딕셔너리
        company: 회사 프로필 딕셔너리
        ref_date: 기준 날짜 (YYYY-MM-DD)
    
    Returns:
        (통과여부, 사유문자열) 튜플
    """
    # 1. 마감일 검증
    bid_deadline = bid.get("bid_date") or bid.get("deadline")
    if bid_deadline:
        try:
            deadline_dt = _parse_date(bid_deadline)
            ref_dt = _parse_date(ref_date)
            if deadline_dt < ref_dt:
                return (False, "REJECTED: 마감일 경과")
        except ValueError:
            # 날짜 파싱 실패 시 통과 처리 (데이터 이슈로 간주)
            pass
    
    # 2. 예산 검증
    bid_budget = bid.get("budget")
    min_budget = company.get("min_project_amount") or company.get("min_project_budget")
    if bid_budget is not None and min_budget is not None:
        try:
            if float(bid_budget) < float(min_budget):
                return (False, "REJECTED: 최소 예산 미달")
        except (ValueError, TypeError):
            pass
    
    # 3. 자격 요건 검증 (업종코드/면허 매칭)
    if not _check_license_match(bid, company):
        return (False, "REJECTED: 자격 요건(업종코드) 불일치")
    
    # 모든 조건 충족
    return (True, "PASSED")