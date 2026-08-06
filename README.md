# 공공 입찰공고 자동 스크리너 에이전트

매일 새벽 쏟아지는 공공 입찰공고 중, 자사 자격요건에 맞고 사업 연관성이 높은 공고만 선별해 **1차 룰 기반 필터링 → 2차 LLM 정성평가** 파이프라인으로 자동 스크리닝하는 시스템입니다.

---

## 📋 프로젝트 개요

| 구분 | 내용 |
|------|------|
| **입력** | 20건 입찰공고 메타데이터(`manifest.json`), 회사 프로필(`company_profile.json`), 공고문 본문(`bids_md/*.md`) |
| **1차 필터** | Python 룰 기반: 마감일 / 최소예산 / 업종코드(면허) 매칭 |
| **2차 평가** | LLM(gpt-5.6-luna) 정성분석: **적극추천 / 검토 / 패스** 3단계 등급 |
| **출력** | `output/output.json` (구조화 데이터), `output/final_report.md` (한 페이지 대시보드) |

---

## 🏗️ 아키텍처

```
project/
├── .env                      # API 키, 베이스 URL, 모델명
├── output/                   # 결과물 (자동 생성)
│   ├── output.json
│   └── final_report.md
├── raw/                      # 원본 데이터 (PDF/MD/JSON)
│   ├── bid_meta/
│   │   ├── manifest.json     # 20건 공고 메타데이터
│   │   ├── company_profile.json
│   │   └── *.json            # 개별 공고 상세 메타
│   ├── bids/                 # 원본 PDF
│   └── bids_md/              # 공고문 마크다운 본문
└── src/
    ├── app.py                # 메인 파이프라인
    ├── loader.py             # 데이터 로드 모듈
    ├── filter.py             # 1차 하드 필터링
    ├── llm.py                # LLM API 호출 및 파싱
    └── reporter.py           # 리포트 생성
```

---

## ⚙️ 환경 설정

### 1. `.env` 파일 생성 (프로젝트 루트)

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_BASE_URL=https://mlapi.run/your-uuid
MODEL_NAME=openai/gpt-5.6-luna
```

> ⚠️ **주의**: `OPENAI_BASE_URL`은 `/v1` 없이 UUID 경로만 입력하세요. 코드에서 자동으로 `/v1`을 보완합니다.

### 2. 의존성 설치

```bash
pip install python-dotenv openai
```

---

## 🚀 실행 방법

```bash
cd /home/elicer/project
python src/app.py
```

### 실행 로그 예시

```
[14:30:00] 파이프라인 시작 (기준일: 2025-08-01)
[14:30:00] 데이터 로드 중...
  - 데이터 경로: /home/elicer/project/raw
  - 회사 프로필 로드 완료: KIA 주식회사
  - 공고 메타데이터 로드 완료: 20건
[14:30:00] [1/20] 처리 중: 20250001-2096 - 지능형 CCTV 관제시스템 고도화
  - 1차 필터링 통과
  - LLM 평가 완료: 검토
...
[14:31:20] 파이프라인 완료
  - 전체: 20건
  - 1차 통과: 16건, 탈락: 4건
  - LLM 등급 분포: {'검토': 12, '적극추천': 1, '패스': 3}
```

---

## 📊 출력 파일 상세

### 1. `output/output.json` (구조화 데이터)

```json
[
  {
    "bid_id": "20250005-9980",
    "title": "자율주행 레벨4 인지·판단 기술",
    "agency": "과학기술정보통신부",
    "budget": 18430000000,
    "deadline": "2025-08-12",
    "status": "PASSED",
    "filter_reason": "PASSED",
    "llm_analysis": {
      "recommendation_grade": "적극추천",
      "summary": "핵심분야 키워드(자율주행, 레벨4, AI) 완전 일치, 핵심실적(자율주행 셔틀 95억) 매칭, 핵심 R&D 예외(컨소시엄/57개월 허용) 적용",
      "pros": [
        "당사 핵심분야(자율주행·모빌리티·차량AI) 100% 부합",
        "자율주행 셔틀 실증 95억 실적 직접 매칭",
        "핵심 R&D 예외: 컨소시엄 필수·57개월 장기 허용"
      ],
      "risks": [
        "컨소시엄 구성 필수(주관기관/참여기관 협의 필요)",
        "57개월 장기 과제로 인력·예산 장기 투입 부담",
        "사업관리계획서·보안대책 등 제출서류 준비 기간 소요"
      ],
      "citation": "공고문 1.입찰개요(사업명: 자율주행 레벨4...), 3.과업내용, 4.평가기준; 회사 핵심분야, 핵심실적 95억, 인력 450명"
    }
  },
  {
    "bid_id": "20250013-3469",
    "title": "스토리지 증설(올플래시 200TB)",
    "status": "REJECTED",
    "filter_reason": "REJECTED: 자격 요건(업종코드) 불일치",
    "llm_analysis": null
  }
]
```

### 2. `output/final_report.md` (한 페이지 대시보드)

```markdown
# 📋 공공 입찰 공고 일일 스크리닝 리포트

생성일시: 2026-08-05 | 전체 공고: 20건 | 1차 통과: 16건 | 1차 탈락: 4건

## 1. 전체 공고 스크리닝 요약 대시보드

| 공고번호 | 발주처 | 사업명 | 예산 | 마감일 | 1차 필터 상태 | 최종 추천 등급 |
|:---|:---|:---|:---|:---|:---|:---:|
| 20250005-9980 | 과기정통부 | 자율주행 레벨4 인지·판단 기술 | 184.3억 | 2025-08-12 | PASSED | 🟢 적극추천 |
| 20250001-2096 | 서울시 | 지능형 CCTV 관제시스템 고도화 | 28.0억 | 2025-08-17 | PASSED | 🟡 검토 |
...

## 2. 주요 추천 공고 세부 분석

### [20250005-9980] 자율주행 레벨4 인지·판단 기술
- 추천 등급: 🟢 적극추천
- 핵심 요약: 당사 핵심분야 키워드 완전 일치, 핵심실적 95억 직접 매칭
- 강점:
  1. 당사 핵심분야(자율주행·모빌리티·차량AI) 100% 부합
  2. 자율주행 셔틀 실증 95억 실적 직접 매칭
  3. 핵심 R&D 예외: 컨소시엄 필수·57개월 장기 허용
- 주요 리스크:
  1. 컨소시엄 구성 필수(주관기관/참여기관 협의 필요)
  2. 57개월 장기 과제로 인력·예산 장기 투입 부담
- 근거 출처: `공고문 1.입찰개요, 3.과업내용, 4.평가기준; 회사 핵심분야, 핵심실적 95억, 인력 450명`

## 3. 1차 필터 탈락 공고 사유

| 공고번호 | 사업명 | 탈락 사유 |
|:---|:---|:---|
| 20250013-3469 | 스토리지 증설(올플래시 200TB) | 자격 요건(업종코드) 불일치 |
| 20250014-6522 | 업무용 노트북 PC 500대 도입 | 자격 요건(업종코드) 불일치 |
| 20250015-8085 | 스토리지 증설(올플래시 200TB) | 자격 요건(업종코드) 불일치 |
| 20250016-5086 | 업무용 노트북 PC 500대 도입 | 자격 요건(업종코드) 불일치 |
```

---

## 🔧 모듈별 상세

### `src/loader.py` — 데이터 로드

| 함수 | 설명 |
|------|------|
| `get_data_dir()` | `./projects/raw/`, `./raw/`, `./data/` 순서로 탐색해 존재하는 경로 반환 |
| `load_company_profile(data_dir)` | `bid_meta/company_profile.json` → 회사 면허, 핵심분야, 핵심실적, 최소예산 |
| `load_manifest(data_dir)` | `bid_meta/manifest.json` → 20건 공고 메타데이터 리스트 |
| `load_bid_markdown(bid_id, data_dir)` | `bids_md/{bid_id}.md` 본문 읽기 (실패 시 빈 문자열) |

### `src/filter.py` — 1차 하드 필터링

```python
def evaluate_hard_rules(bid: dict, company: dict, ref_date: str = "2025-08-01") -> tuple[bool, str]:
    """
    순차 검증:
    1. 마감일(bid_date) < ref_date        → (False, "REJECTED: 마감일 경과")
    2. 예산(budget) < min_project_amount  → (False, "REJECTED: 최소 예산 미달")
    3. 업종코드 매칭 실패                  → (False, "REJECTED: 자격 요건(업종코드) 불일치")
    모두 통과                              → (True, "PASSED")
    """
```

**카테고리별 필요 면허 매핑** (`CATEGORY_LICENSE_MAP`):
- 정보화사업: 소프트웨어사업, 전자계산조직응용사업, 정보통신공사업, 정보처리시스템설계, 일반소프트웨어개발사업
- 연구개발사업: 소프트웨어사업, 전자계산조직응용사업, 정보처리시스템설계, 기업부설연구소, 연구개발
- 시설공사: 건설업(토목공사), 건설업(건축공사), 건설업(전기공사), 종합건설업
- 용역: 소프트웨어사업, 전자계산조직응용사업, 정보보호관리체계(ISMS), 정보통신공사업
- 물품구매: 나라장터, 물품등록, 직접생산, 제조

### `src/llm.py` — LLM 정성 평가

| 함수 | 설명 |
|------|------|
| `get_llm_client()` | `.env`에서 키/URL 읽어 OpenAI 클라이언트 생성 (`base_url` 자동 `/v1` 보완) |
| `analyze_bid_qualification(bid, bid_md, company)` | 프롬프트 구성 → API 호출 → JSON 파싱 → 폴백 포함 반환 |

**시스템 프롬프트 핵심 규칙**:
- **적극추천**: 핵심분야 키워드 ≥2개 + 핵심실적 금액/규모 매칭 (핵심 R&D는 컨소시엄/장기/대규모 허용)
- **검토**: 부분 매칭, 리스크 존재, 금지분야·비핵심분야·대형시설공사 해당
- **패스**: 핵심분야 불일치, 금지분야, 과도한 리스크
- **출력**: `recommendation_grade`, `summary`, `pros[]`, `risks[]`, `citation`

> 💡 `temperature` 파라미터 미전송(모델 기본값 1 사용), `max_completion_tokens=2000`

### `src/reporter.py` — 리포트 생성

| 함수 | 설명 |
|------|------|
| `save_output_json(results, path)` | `output/output.json` 저장 (디렉토리 자동 생성) |
| `save_markdown_report(results, path)` | `output/final_report.md` 저장 (대시보드 + 상세분석 + 탈락표) |

### `src/app.py` — 메인 파이프라인

```python
def main(ref_date: str = "2025-08-01") -> List[Dict]:
    1. loader로 데이터 로드
    2. 20건 순회하며 filter.evaluate_hard_rules()
    3. PASSED만 llm.analyze_bid_qualification() 호출
    4. REJECTED는 llm_analysis: null
    5. 예외 발생 시 해당 건만 에러 기록 후 계속 진행
    6. reporter로 JSON/MD 저장
```

---

## 📈 검증 결과 (20건 데이터 기준)

| 구분 | 건수 | 비고 |
|------|------|------|
| **전체** | 20 | - |
| 1차 PASSED | 16 | 정보화/연구개발/시설공사/용역 |
| 1차 REJECTED | 4 | 물품구매 4건 (면허 미보유) |
| **적극추천적극추 | 1 | 자율주행 레벨4) | 핵심분+실적+핵심R&D 예외 |
| **검토** | 12 |분 매칭,|
| **패스** | 패스 | 반 | , | 핵심분야 불일치, 금지분야 |

---

## �� |

---

## 🛠️⚙️  커밍 LLM404 Not F |  base_url에 `/v1`/v1/ 자동  |  |
 400 Bad Request | F `model_name`gpt-5.6-luna만 지원 | 미전송 기본값1 � |  |  |

---

## 📝 📄 MIT

---

**실행 확인:**
python src/app.py` → 무�
- `output/output`output/final_report.md` 자동
---

** .env` ` ** � �** : ** `.env`절대 커밋 금지 (`.gitignore` 포함됨)
2. **대용량 PDF** (`raw/bids/*.pdf`) — 필요 시 Git LFS 또는 별도 스토리지 권장
3. **캐시 파일** (`__pycache__/`, `*.pyc`) — 무시됨

---
 *
 *이 20개 공공 입찰공고 자동 스크리너 — KIA 주식회사 맞춤형*
 */