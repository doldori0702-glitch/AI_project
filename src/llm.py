"""LLM 연동 및 정성 평가 모듈: OpenAI 호환 API를 호출하여 공고 정성 평가 수행."""

import os
import json
import re
from typing import Dict, Any
from openai import OpenAI
from dotenv import load_dotenv

# .env 로드
load_dotenv()


def get_llm_client() -> OpenAI:
    """
    .env에서 API 키와 베이스 URL을 읽어 OpenAI 클라이언트를 생성합니다.

    Returns:
        설정된 OpenAI 클라이언트 객체
    """
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_BASE_URL")

    if not api_key:
        raise ValueError("OPENAI_API_KEY가 .env에 설정되지 않았습니다.")
    if not base_url:
        raise ValueError("OPENAI_BASE_URL이 .env에 설정되지 않았습니다.")

    # OpenAI 호환 API는 base_url에 /v1 경로가 있어야 chat/completions 엔드포인트가 정상 동작함.
    # SDK가 뒤에 /chat/completions를 붙이므로 base_url이 /v1로 끝나지 않으면 404가 발생한다.
    base_url = base_url.strip().rstrip("/")
    if not base_url.endswith("/v1"):
        base_url += "/v1"

    return OpenAI(
        api_key=api_key,
        base_url=base_url,
    )


# 시스템 프롬프트: KIA 영업기획팀 깐깐한 입찰 분석 전문가
SYSTEM_PROMPT = """당신은 KIA 영업기획팀의 입찰 분석 전문가입니다.
당사의 핵심 사업 분야는 오직 다음 3가지뿐입니다:
1. 자율주행 (셔틀/버스 운영, 레벨4-5 인지판단제어, 실증사업, V2X/C-ITS)
2. 스마트 모빌리티 (차량관제, 배차/예약 플랫폼, 커넥티드카, MaaS, 충전인프라)
3. 차량/R&D 특화 AI (차량용 임베디드 AI, 센서퓨전, 주행데이터 분석, 디지털트윈)

[절대 규칙 - 예외 없음]
- 위 3개 분야와 정확히 일치하지 않으면 → 무조건 "검토" 또는 "패스"
- "적극추천"은 전체 통과건의 20% 이하(최대 3개)로 제한
- 다음 분야는 절대 "적극추천" 금지: CCTV관제, 빅데이터, 블록체인, 클라우드, DB튜닝, 모바일앱/포털, SW자산관리, 정보보호컨설팅, 취약점진단, 데이터품질, 물품구매(HW/노트북/서버), 일반시설공사(토목/건축/리모델링), 우주/양자/반도체R&D

[분류 규칙 - 순서대로 판단]
1. 공고명이 '자율주행', '모빌리티', '차량AI', 'V2X', 'C-ITS', '커넥티드카', '자율주행셔틀'을 포함하는가? → YES: 2번으로 / NO: "검토"
2. 당사 실적(자율주행셔틀운영, 자율주행레벨4R&D)과 직접 매칭되는가? → YES: "적극추천" 후보 / NO: "검토"
3. 컨소시엄필수/대형공사/가격경쟁/장기사업 리스크 있는가? → YES: "검토"로 강등
   → 단, **핵심 R&D(연구개발사업 분류 + 핵심분야 키워드 + 당사 핵심실적 매칭)**인 경우는 예외로 "적극추천" 유지

출력: JSON만 (recommendation_grade, summary, pros, risks, citation)"""


def _build_prompt(bid: Dict[str, Any], bid_md: str, company: Dict[str, Any]) -> str:
    """
    LLM 평가용 프롬프트를 구성합니다. (시스템 프롬프트의 규칙을 그대로 수행하도록 데이터만 전달)
    """
    company_name = company.get("company_name", "당사")
    licenses = company.get("licenses", [])
    license_names = [l.get("name", "") for l in licenses if isinstance(l, dict)]
    track_records = company.get("track_records", [])
    tech_staff = company.get("technical_staff", {})

    # 주요 실적 요약 (최근 5건)
    track_summary = "\n".join(
        f"- {t.get('project_name', '')} ({t.get('year', '')}년, {t.get('amount_display', '')}, {t.get('category', '')})"
        for t in track_records[:5]
    )

    license_summary = ", ".join(license_names[:8])
    staff_count = tech_staff.get("count", 0)
    senior_count = tech_staff.get("senior_above", 0)

    bid_title = bid.get("title", "")
    bid_category = bid.get("category", "")
    bid_budget = bid.get("budget", 0)
    bid_duration = bid.get("duration_months", 0)
    bid_agency = bid.get("agency", "")
    eval_criteria = bid.get("eval_criteria", {})
    price_weight = eval_criteria.get("가격", 0)
    qualifications = bid.get("qualifications", [])
    qual_text = " ".join(qualifications) if isinstance(qualifications, list) else str(qualifications)

    prompt = f"""당사는 {company_name}의 입찰 사업 검토 담당자입니다. 아래 공고를 분석하여 적합성을 평가하세요.

## [회사 핵심 프로필]
- 회사: {company_name} (자동차 제조·자율주행 솔루션)
- 핵심 분야: 자율주행, 스마트 모빌리티, 차량/R&D 특화 AI (이 3개만 해당)
- 핵심 실적: 자율주행 셔틀 운영(150억), 자율주행 레벨4 R&D(95억)
- 면허: {license_summary}
- 인력: {staff_count}명 (고급 {senior_count}명)

## [대상 공고]
- 공고번호: {bid.get("bid_no", "")}
- 공고명: {bid_title}
- 분류: {bid_category}
- 예산: {bid_budget:,}원 ({bid_budget/1e8:.1f}억)
- 기간: {bid_duration}개월
- 발주처: {bid_agency}
- 가격배점: {price_weight}%
- 자격요건: {qual_text}

## [공고문 본문 (앞부분 6000자)]
{bid_md[:6000]}

## [출력 형식 - JSON만]
{{
  "recommendation_grade": "적극추천|검토|패스",
  "summary": "한 문장: 핵심분야 일치 여부와 주된 사유",
  "pros": ["구체적 강점 (실적/기술/면허 매칭 위주)"],
  "risks": ["구체적 리스크 (금지분야/단순용역/컨소시엄/가격경쟁/무관분야 등)"],
  "citation": "공고문 섹션/회사프로필 항목"
}}"""
    return prompt


def _parse_llm_response(response_text: str) -> Dict[str, Any]:
    """
    LLM 응답에서 JSON을 추출하고 파싱합니다.
    마크다운 코드 블록 제거 후 json.loads로 파싱.
    """
    cleaned = response_text.strip()

    # ```json ... ``` 패턴 제거
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines)

    # JSON 부분만 추출 (첫 { 부터 마지막 } 까지)
    json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if json_match:
        cleaned = json_match.group(0)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        # 파싱 실패 시 기본 구조 반환
        return {
            "recommendation_grade": "패스",
            "summary": f"LLM 응답 파싱 실패: {str(e)}",
            "pros": [],
            "risks": ["응답 파싱 오류"],
            "citation": "LLM 응답 원문 참조 필요"
        }


def _get_fallback_analysis(bid: Dict[str, Any], error_msg: str = "") -> Dict[str, Any]:
    """API 오류 또는 파싱 실패 시 반환할 최소 Fallback 분석 결과"""
    return {
        "recommendation_grade": "검토",
        "summary": f"LLM 호출 실패로 기본값 반환: {error_msg[:100]}" if error_msg else "LLM 호출 실패로 기본값 반환",
        "pros": [],
        "risks": ["LLM 평가 불가 - 수동 검토 필요"],
        "citation": f"bid_meta/manifest.json {bid.get('bid_no', '')}, company_profile.json"
    }


def analyze_bid_qualification(
    bid: Dict[str, Any],
    bid_md: str,
    company: Dict[str, Any]
) -> Dict[str, Any]:
    """
    통과된 공고에 대해 LLM 정성 평가를 수행합니다.

    Args:
        bid: 공고 메타데이터
        bid_md: 공고문 본문 마크다운
        company: 회사 프로필

    Returns:
        분석 결과 딕셔너리 (recommendation_grade, summary, pros, risks, citation)
    """
    client = get_llm_client()
    model_name = os.getenv("MODEL_NAME", "openai/gpt-5.6-luna")

    prompt = _build_prompt(bid, bid_md, company)

    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            # 이 모델(gpt-5.6-luna)은 temperature 기본값(1)만 지원하므로 파라미터를 보내지 않음.
            max_completion_tokens=2000,
        )

        response_text = response.choices[0].message.content
        if not response_text:
            return _get_fallback_analysis(bid, "빈 응답")

        result = _parse_llm_response(response_text)

        # 필수 필드 검증 및 기본값 설정
        required_fields = {
            "recommendation_grade": "검토",
            "summary": "분석 완료",
            "pros": [],
            "risks": [],
            "citation": ""
        }

        for key, default in required_fields.items():
            if key not in result or not result[key]:
                result[key] = default

        # recommendation_grade 검증
        valid_grades = ["적극추천", "검토", "패스"]
        if result["recommendation_grade"] not in valid_grades:
            result["recommendation_grade"] = "검토"

        return result

    except Exception as e:
        # 모든 예외를 잡아서 fallback 반환
        return _get_fallback_analysis(bid, str(e))