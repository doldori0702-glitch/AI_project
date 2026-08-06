"""데이터 로드 모듈: 입찰 공고 메타데이터, 회사 프로필, 공고문 본문을 안전하게 로드합니다."""

import os
import json
from pathlib import Path
from typing import Dict, List, Optional, Any


def get_data_dir() -> str:
    """
    데이터 루트 경로를 찾아 반환합니다.
    우선순위: ./projects/raw/ -> ./raw/ -> ./data/
    """
    candidates = [
        Path("./projects/raw"),
        Path("./raw"),
        Path("./data"),
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir():
            return str(candidate.resolve())
    # 기본값 반환 (존재하지 않아도 경로 반환)
    return str(Path("./projects/raw").resolve())


def load_company_profile(data_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    회사의 자격, 실적, 최소 예산 정보를 읽어 딕셔너리로 반환합니다.
    
    Args:
        data_dir: 데이터 루트 경로 (None이면 자동 탐색)
    
    Returns:
        회사 프로필 딕셔너리
    """
    if data_dir is None:
        data_dir = get_data_dir()
    
    profile_path = Path(data_dir) / "bid_meta" / "company_profile.json"
    
    try:
        with open(profile_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"회사 프로필 파일을 찾을 수 없습니다: {profile_path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"회사 프로필 JSON 파싱 오류: {e}")


def load_manifest(data_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    입찰 공고 메타데이터 리스트를 반환합니다.
    
    Args:
        data_dir: 데이터 루트 경로 (None이면 자동 탐색)
    
    Returns:
        20개 공고 메타데이터 리스트
    """
    if data_dir is None:
        data_dir = get_data_dir()
    
    manifest_path = Path(data_dir) / "bid_meta" / "manifest.json"
    
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("files", [])
    except FileNotFoundError:
        raise FileNotFoundError(f"매니페스트 파일을 찾을 수 없습니다: {manifest_path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"매니페스트 JSON 파싱 오류: {e}")


def load_bid_markdown(bid_id: str, data_dir: Optional[str] = None) -> str:
    """
    입찰 공고 본문 마크다운 파일을 읽어 텍스트로 반환합니다.
    
    Args:
        bid_id: 공고 번호 (예: "20250001-2096")
        data_dir: 데이터 루트 경로 (None이면 자동 탐색)
    
    Returns:
        마크다운 본문 텍스트 (파일 없거나 읽기 실패 시 빈 문자열)
    """
    if data_dir is None:
        data_dir = get_data_dir()
    
    bids_md_dir = Path(data_dir) / "bids_md"
    if not bids_md_dir.exists():
        return ""
    
    # 1. bid_id가 포함된 파일명으로 검색 (가장 정확)
    for md_file in bids_md_dir.glob(f"*_{bid_id}.md"):
        try:
            with open(md_file, "r", encoding="utf-8") as f:
                return f.read()
        except Exception:
            continue
    
    # 2. bid_id로 시작하는 파일 검색
    for md_file in bids_md_dir.glob(f"{bid_id}*.md"):
        try:
            with open(md_file, "r", encoding="utf-8") as f:
                return f.read()
        except Exception:
            continue
    
    # 3. 전체 파일에서 bid_id 포함 여부 확인
    for md_file in bids_md_dir.glob("*.md"):
        if bid_id in md_file.stem:
            try:
                with open(md_file, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                continue
    
    return ""


def load_bid_markdown_by_title(title: str, data_dir: Optional[str] = None) -> str:
    """
    공고명으로 마크다운 파일을 찾아 읽습니다. (manifest의 title 기준)
    """
    if data_dir is None:
        data_dir = get_data_dir()
    
    bids_md_dir = Path(data_dir) / "bids_md"
    if not bids_md_dir.exists():
        return ""
    
    # 제목으로 파일명 매칭 시도
    for md_file in bids_md_dir.glob("*.md"):
        if title in md_file.stem:
            try:
                with open(md_file, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                continue
    return ""