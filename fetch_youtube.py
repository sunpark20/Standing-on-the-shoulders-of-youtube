"""YouTube 채널 영상 메타데이터 수집 스크립트.

두 유튜브 채널(t3chfeed, Allbareun)의 2025~2026년 영상 제목/설명에서
주식 종목 티커를 추출한다.
"""

import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ["YOUTUBE_API_KEY"]
BASE_URL = "https://www.googleapis.com/youtube/v3"

CHANNELS = {
    "t3chfeed": "@t3chfeed",
    "Allbareun": "@Allbareun",
}

# 2025-01-01 이후 영상만 수집
PUBLISHED_AFTER = "2025-01-01T00:00:00Z"

OUTPUT_DIR = Path("data")


def api_get(endpoint: str, params: dict) -> dict:
    params["key"] = API_KEY
    url = f"{BASE_URL}/{endpoint}?{urlencode(params)}"
    with urlopen(url) as resp:
        return json.loads(resp.read().decode())


def resolve_channel_id(handle: str) -> str:
    """YouTube 핸들(@username)로 채널 ID를 조회한다."""
    data = api_get("channels", {"forHandle": handle, "part": "id,snippet"})
    items = data.get("items", [])
    if not items:
        raise ValueError(f"채널을 찾을 수 없음: {handle}")
    channel = items[0]
    print(f"  채널명: {channel['snippet']['title']}")
    print(f"  채널ID: {channel['id']}")
    return channel["id"]


def fetch_all_videos(channel_id: str) -> list[dict]:
    """채널의 2025년 이후 모든 영상 메타데이터를 가져온다."""
    videos = []
    page_token = None

    while True:
        params = {
            "part": "snippet",
            "channelId": channel_id,
            "type": "video",
            "order": "date",
            "maxResults": 50,
            "publishedAfter": PUBLISHED_AFTER,
        }
        if page_token:
            params["pageToken"] = page_token

        data = api_get("search", params)

        for item in data.get("items", []):
            snippet = item["snippet"]
            videos.append({
                "video_id": item["id"]["videoId"],
                "title": snippet["title"],
                "description": snippet["description"],
                "published_at": snippet["publishedAt"],
                "channel": snippet["channelTitle"],
            })

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    videos.sort(key=lambda v: v["published_at"])
    return videos


def extract_tickers_from_text(text: str) -> set[str]:
    """텍스트에서 주식 티커 패턴($TSLA, TSLA 등)을 추출한다."""
    # $TICKER 패턴
    dollar_tickers = set(re.findall(r"\$([A-Z]{2,5})", text))

    # 알려진 종목명 → 티커 매핑 (한국어 포함)
    known_mappings = {
        "테슬라": "TSLA", "팔란티어": "PLTR", "엔비디아": "NVDA",
        "아이온큐": "IONQ", "사운드하운드": "SOUN", "리게티": "RGTI",
        "조비": "JOBY", "아쳐": "ACHR", "힘스": "HIMS",
        "마이크로소프트": "MSFT", "구글": "GOOGL", "아마존": "AMZN",
        "메타": "META", "애플": "AAPL", "브로드컴": "AVGO",
        "마벨": "MRVL", "퀄컴": "QCOM", "마이크론": "MU",
        "AMD": "AMD", "ARM": "ARM", "인텔": "INTC",
        "슈퍼마이크로": "SMCI", "버티브": "VRT",
        "컨스텔레이션": "CEG", "비스트라": "VST",
        "퍼스트솔라": "FSLR", "노보노디스크": "NVO",
        "일라이릴리": "LLY", "로쿠": "ROKU",
        "스노우플레이크": "SNOW", "데이터독": "DDOG",
        "크라우드스트라이크": "CRWD", "몽고DB": "MDB",
        "코어위브": "CRWV", "어펌": "AFRM", "업스타트": "UPST",
        "로빈후드": "HOOD", "코인베이스": "COIN",
        "로켓랩": "RKLB", "아스트라": "ASTR",
        "Tesla": "TSLA", "Palantir": "PLTR", "NVIDIA": "NVDA",
        "IonQ": "IONQ", "SoundHound": "SOUN", "Rigetti": "RGTI",
        "Joby": "JOBY", "Archer": "ACHR",
        "Hims": "HIMS", "CoreWeave": "CRWV",
        "Rocket Lab": "RKLB", "Affirm": "AFRM",
    }

    name_tickers = set()
    text_upper = text.upper()
    for name, ticker in known_mappings.items():
        if name.upper() in text_upper or name in text:
            name_tickers.add(ticker)

    return dollar_tickers | name_tickers


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    all_results = {}

    for name, handle in CHANNELS.items():
        print(f"\n{'='*60}")
        print(f"채널 수집: {name} ({handle})")
        print(f"{'='*60}")

        try:
            channel_id = resolve_channel_id(handle)
        except (ValueError, HTTPError) as e:
            print(f"  오류: {e}")
            continue

        videos = fetch_all_videos(channel_id)
        print(f"  수집된 영상 수: {len(videos)}")

        # 각 영상에서 티커 추출
        for video in videos:
            combined_text = f"{video['title']} {video['description']}"
            video["tickers"] = sorted(extract_tickers_from_text(combined_text))

        all_results[name] = videos

        # 채널별 JSON 저장
        output_path = OUTPUT_DIR / f"{name}_videos.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(videos, f, ensure_ascii=False, indent=2)
        print(f"  저장: {output_path}")

    # 전체 티커 요약
    print(f"\n{'='*60}")
    print("종목 티커 요약")
    print(f"{'='*60}")

    for name, videos in all_results.items():
        ticker_counts: dict[str, int] = {}
        for video in videos:
            for ticker in video["tickers"]:
                ticker_counts[ticker] = ticker_counts.get(ticker, 0) + 1

        sorted_tickers = sorted(ticker_counts.items(), key=lambda x: -x[1])
        print(f"\n[{name}] 총 {len(videos)}개 영상에서 추출된 티커:")
        for ticker, count in sorted_tickers:
            print(f"  {ticker:6s} — {count}회 언급")

    # 요약 JSON 저장
    summary_path = OUTPUT_DIR / "ticker_summary.json"
    summary = {}
    for name, videos in all_results.items():
        ticker_counts = {}
        for video in videos:
            for ticker in video["tickers"]:
                ticker_counts[ticker] = ticker_counts.get(ticker, 0) + 1
        summary[name] = ticker_counts

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n요약 저장: {summary_path}")


if __name__ == "__main__":
    main()
