"""YouTube 영상 자막 수집 + 종목 티커 추출 스크립트.

fetch_youtube.py에서 수집한 영상 목록의 자막을 가져와서
더 정확한 종목 티커를 추출한다.
"""

import json
import re
import time
from pathlib import Path

from youtube_transcript_api import YouTubeTranscriptApi

DATA_DIR = Path("data")

# 한국어 종목명 → 티커 매핑 (확장)
KNOWN_MAPPINGS = {
    # 대형 테크
    "테슬라": "TSLA", "팔란티어": "PLTR", "엔비디아": "NVDA",
    "마이크로소프트": "MSFT", "구글": "GOOGL", "알파벳": "GOOGL",
    "아마존": "AMZN", "메타": "META", "애플": "AAPL",
    # AI / 소프트웨어
    "아이온큐": "IONQ", "사운드하운드": "SOUN", "리게티": "RGTI",
    "템퍼스": "TEM", "빅베어": "BBAI", "C3ai": "AI", "c3 ai": "AI",
    "세일즈포스": "CRM", "서비스나우": "NOW", "스노우플레이크": "SNOW",
    "데이터독": "DDOG", "크라우드스트라이크": "CRWD", "몽고디비": "MDB",
    "코히어": "COHERE",  # 비상장
    # 반도체
    "브로드컴": "AVGO", "마벨": "MRVL", "퀄컴": "QCOM",
    "마이크론": "MU", "인텔": "INTC", "AMD": "AMD", "ARM": "ARM",
    "TSMC": "TSM", "슈퍼마이크로": "SMCI",
    # eVTOL / 항공
    "조비": "JOBY", "아쳐": "ACHR", "아처": "ACHR",
    "릴리움": "LILM", "로켓랩": "RKLB",
    # 헬스케어
    "힘스": "HIMS", "노보노디스크": "NVO", "일라이릴리": "LLY",
    "트랜스메딕스": "TMDX",
    # 에너지 / 인프라
    "블룸에너지": "BE", "블룸 에너지": "BE",
    "버티브": "VRT", "컨스텔레이션": "CEG", "비스트라": "VST",
    "이튼": "ETN", "퍼스트솔라": "FSLR",
    # 핀테크 / 크립토
    "코인베이스": "COIN", "로빈후드": "HOOD", "어펌": "AFRM",
    "업스타트": "UPST", "서클": "CRCL", "스트라이프": "STRIPE",
    # 이커머스 / 기타
    "씨리미티드": "SE", "핀터레스트": "PINS", "로쿠": "ROKU",
    "메르카도리브레": "MELI", "코어위브": "CRWV",
    "안두릴": "ANDURIL",  # 비상장
    "오라클": "ORCL", "쇼피파이": "SHOP",
    # 영어 이름도 매핑
    "Tesla": "TSLA", "Palantir": "PLTR", "NVIDIA": "NVDA",
    "IonQ": "IONQ", "SoundHound": "SOUN", "Rigetti": "RGTI",
    "Tempus": "TEM", "BigBear": "BBAI",
    "Joby": "JOBY", "Archer": "ACHR",
    "Hims": "HIMS", "Bloom Energy": "BE", "Bloom": "BE_CANDIDATE",
    "Vertiv": "VRT", "Constellation": "CEG",
    "Pinterest": "PINS", "Sea Limited": "SE",
    "TransMedics": "TMDX", "MercadoLibre": "MELI",
    "CoreWeave": "CRWV", "Anduril": "ANDURIL",
    "Robinhood": "HOOD", "Coinbase": "COIN",
    "Oracle": "ORCL", "Rocket Lab": "RKLB",
    "Affirm": "AFRM", "Upstart": "UPST",
}

# $TICKER 패턴으로 추출
TICKER_PATTERN = re.compile(r"\$([A-Z]{2,5})")

# 알려진 티커 직접 매칭 (대문자 단어)
KNOWN_TICKERS = {
    "TSLA", "PLTR", "NVDA", "IONQ", "SOUN", "RGTI", "TEM",
    "HIMS", "JOBY", "ACHR", "BBAI", "SMCI", "AVGO", "MRVL",
    "AMD", "ARM", "QCOM", "INTC", "TSM", "MU",
    "BE", "VRT", "CEG", "VST", "ETN", "FSLR",
    "COIN", "HOOD", "AFRM", "UPST", "CRCL",
    "SE", "PINS", "ROKU", "MELI", "CRWV", "ORCL", "SHOP",
    "META", "AAPL", "MSFT", "GOOGL", "AMZN",
    "CRM", "NOW", "SNOW", "DDOG", "CRWD", "MDB",
    "NVO", "LLY", "TMDX", "RKLB", "LILM",
}


def extract_tickers(text: str) -> set[str]:
    """자막 텍스트에서 종목 티커를 추출한다."""
    tickers = set()

    # $TICKER 패턴
    for match in TICKER_PATTERN.findall(text):
        if match in KNOWN_TICKERS:
            tickers.add(match)

    # 한국어/영어 이름 매핑
    text_lower = text.lower()
    for name, ticker in KNOWN_MAPPINGS.items():
        if name.lower() in text_lower:
            if ticker == "BE_CANDIDATE":
                # "Bloom"만으로는 BE 확정 어려움, "Bloom Energy" 별도 체크
                continue
            tickers.add(ticker)

    return tickers


def fetch_transcript(video_id: str) -> str | None:
    """영상의 한국어 자막을 가져온다. 없으면 None."""
    ytt = YouTubeTranscriptApi()
    try:
        result = ytt.fetch(video_id, languages=["ko"])
        return " ".join(s.text for s in result.snippets)
    except Exception:
        pass

    # 한국어 없으면 영어 시도
    try:
        result = ytt.fetch(video_id, languages=["en"])
        return " ".join(s.text for s in result.snippets)
    except Exception:
        pass

    # 자동생성 자막 시도
    try:
        result = ytt.fetch(video_id)
        return " ".join(s.text for s in result.snippets)
    except Exception:
        return None


def process_channel(channel_name: str) -> list[dict]:
    """채널의 모든 영상 자막을 수집하고 티커를 추출한다."""
    videos_path = DATA_DIR / f"{channel_name}_videos.json"
    with open(videos_path, encoding="utf-8") as f:
        videos = json.load(f)

    total = len(videos)
    for i, video in enumerate(videos):
        video_id = video["video_id"]
        print(f"  [{i + 1}/{total}] {video['title'][:50]}...", end=" ", flush=True)

        transcript = fetch_transcript(video_id)
        if transcript:
            video["transcript"] = transcript
            video["transcript_tickers"] = sorted(extract_tickers(transcript))
            print(f"OK ({len(transcript)}자, 티커: {video['transcript_tickers']})")
        else:
            video["transcript"] = None
            video["transcript_tickers"] = []
            print("자막 없음")

        # rate limit 방지
        time.sleep(0.3)

    return videos


def main():
    all_results = {}

    for channel_name in ["t3chfeed", "Allbareun"]:
        print(f"\n{'='*60}")
        print(f"자막 수집: {channel_name}")
        print(f"{'='*60}")

        videos = process_channel(channel_name)
        all_results[channel_name] = videos

        # 자막 포함 JSON 저장
        output_path = DATA_DIR / f"{channel_name}_transcripts.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(videos, f, ensure_ascii=False, indent=2)
        print(f"\n저장: {output_path}")

    # 자막 기반 티커 요약
    print(f"\n{'='*60}")
    print("자막 기반 종목 티커 요약 (제목+설명 vs 자막)")
    print(f"{'='*60}")

    for channel_name, videos in all_results.items():
        title_tickers: dict[str, int] = {}
        transcript_tickers: dict[str, int] = {}

        for video in videos:
            for t in video.get("tickers", []):
                title_tickers[t] = title_tickers.get(t, 0) + 1
            for t in video.get("transcript_tickers", []):
                transcript_tickers[t] = transcript_tickers.get(t, 0) + 1

        # 자막에서만 새로 발견된 티커
        new_tickers = set(transcript_tickers.keys()) - set(title_tickers.keys())

        print(f"\n[{channel_name}]")
        print(f"  제목/설명에서 추출: {len(title_tickers)}종목")
        print(f"  자막에서 추출: {len(transcript_tickers)}종목")
        print(f"  자막에서 새로 발견: {len(new_tickers)}종목")

        if new_tickers:
            print(f"  ★ 새로 발견된 종목: {sorted(new_tickers)}")

        sorted_transcript = sorted(transcript_tickers.items(), key=lambda x: -x[1])
        print(f"\n  자막 기반 티커 순위:")
        for ticker, count in sorted_transcript:
            marker = " ★NEW" if ticker in new_tickers else ""
            print(f"    {ticker:6s} — {count}회 언급{marker}")

    # 요약 저장
    summary = {}
    for channel_name, videos in all_results.items():
        ticker_details: dict[str, list] = {}
        for video in videos:
            for t in video.get("transcript_tickers", []):
                if t not in ticker_details:
                    ticker_details[t] = []
                ticker_details[t].append({
                    "video_id": video["video_id"],
                    "title": video["title"],
                    "date": video["published_at"],
                })
        summary[channel_name] = ticker_details

    summary_path = DATA_DIR / "transcript_ticker_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n요약 저장: {summary_path}")


if __name__ == "__main__":
    main()
