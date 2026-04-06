"""YouTube 음성 다운로드 → Whisper 텍스트 변환 → 종목 추출 파이프라인.

자막이 없는 영상의 음성을 다운로드하고 mlx-whisper로 텍스트 변환 후
종목 티커를 추출한다.
"""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import mlx_whisper

DATA_DIR = Path("data")
AUDIO_DIR = DATA_DIR / "audio"

# ── 종목 매핑 (fetch_transcripts.py와 동일) ──

KNOWN_MAPPINGS = {
    "테슬라": "TSLA", "팔란티어": "PLTR", "엔비디아": "NVDA",
    "마이크로소프트": "MSFT", "구글": "GOOGL", "알파벳": "GOOGL",
    "아마존": "AMZN", "메타": "META", "애플": "AAPL",
    "아이온큐": "IONQ", "사운드하운드": "SOUN", "리게티": "RGTI",
    "템퍼스": "TEM", "빅베어": "BBAI", "C3ai": "AI", "c3 ai": "AI",
    "세일즈포스": "CRM", "서비스나우": "NOW", "스노우플레이크": "SNOW",
    "데이터독": "DDOG", "크라우드스트라이크": "CRWD", "몽고디비": "MDB",
    "브로드컴": "AVGO", "마벨": "MRVL", "퀄컴": "QCOM",
    "마이크론": "MU", "인텔": "INTC", "AMD": "AMD", "ARM": "ARM",
    "TSMC": "TSM", "슈퍼마이크로": "SMCI",
    "조비": "JOBY", "아쳐": "ACHR", "아처": "ACHR",
    "릴리움": "LILM", "로켓랩": "RKLB",
    "힘스": "HIMS", "노보노디스크": "NVO", "일라이릴리": "LLY",
    "트랜스메딕스": "TMDX",
    "블룸에너지": "BE", "블룸 에너지": "BE",
    "버티브": "VRT", "컨스텔레이션": "CEG", "비스트라": "VST",
    "이튼": "ETN", "퍼스트솔라": "FSLR",
    "코인베이스": "COIN", "로빈후드": "HOOD", "어펌": "AFRM",
    "업스타트": "UPST", "서클": "CRCL", "스트라이프": "STRIPE",
    "씨리미티드": "SE", "핀터레스트": "PINS", "로쿠": "ROKU",
    "메르카도리브레": "MELI", "코어위브": "CRWV",
    "안두릴": "ANDURIL", "오라클": "ORCL", "쇼피파이": "SHOP",
    "도어대시": "DASH", "우버": "UBER", "리프트": "LYFT",
    "스퀘어": "XYZ", "블록": "XYZ",
    "클라우드플레어": "NET", "유니티": "U", "앱러빈": "APP",
    "트레이드데스크": "TTD", "디지털오션": "DOCN",
    "마라홀딩스": "MARA", "라이엇": "RIOT",
    "마이크로스트래티지": "MSTR", "스트래티지": "MSTR",
    "Tesla": "TSLA", "Palantir": "PLTR", "NVIDIA": "NVDA",
    "IonQ": "IONQ", "SoundHound": "SOUN", "Rigetti": "RGTI",
    "Tempus": "TEM", "BigBear": "BBAI",
    "Joby": "JOBY", "Archer": "ACHR",
    "Hims": "HIMS", "Bloom Energy": "BE",
    "Vertiv": "VRT", "Constellation Energy": "CEG",
    "Pinterest": "PINS", "Sea Limited": "SE",
    "TransMedics": "TMDX", "MercadoLibre": "MELI",
    "CoreWeave": "CRWV", "Anduril": "ANDURIL",
    "Robinhood": "HOOD", "Coinbase": "COIN",
    "Oracle": "ORCL", "Rocket Lab": "RKLB",
    "Affirm": "AFRM", "Upstart": "UPST",
    "DoorDash": "DASH", "Uber": "UBER",
    "Cloudflare": "NET", "AppLovin": "APP",
    "Trade Desk": "TTD",
}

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
    "DASH", "UBER", "LYFT", "NET", "APP", "TTD", "DOCN",
    "MARA", "RIOT", "MSTR", "XYZ", "U",
}

TICKER_PATTERN = re.compile(r"\$([A-Z]{2,5})")


def extract_tickers(text: str) -> set[str]:
    tickers = set()
    for match in TICKER_PATTERN.findall(text):
        if match in KNOWN_TICKERS:
            tickers.add(match)
    text_lower = text.lower()
    for name, ticker in KNOWN_MAPPINGS.items():
        if name.lower() in text_lower:
            tickers.add(ticker)
    tickers.discard("STRIPE")
    tickers.discard("ANDURIL")
    tickers.discard("COHERE")
    return tickers


def download_audio(video_id: str) -> Path | None:
    """yt-dlp로 음성만 다운로드한다."""
    output_path = AUDIO_DIR / f"{video_id}.m4a"
    if output_path.exists():
        return output_path

    try:
        subprocess.run(
            [
                "yt-dlp",
                "-f", "bestaudio[ext=m4a]/bestaudio",
                "-o", str(output_path),
                "--no-playlist",
                "--quiet",
                "--no-warnings",
                f"https://www.youtube.com/watch?v={video_id}",
            ],
            check=True,
            timeout=120,
            capture_output=True,
        )
        return output_path if output_path.exists() else None
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None


def transcribe_audio(audio_path: Path) -> str | None:
    """mlx-whisper로 음성을 텍스트로 변환한다."""
    try:
        result = mlx_whisper.transcribe(
            str(audio_path),
            path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
            language="ko",
        )
        return result.get("text", "")
    except Exception as e:
        print(f"    transcribe 오류: {e}")
        return None


def process_videos(channel_name: str) -> list[dict]:
    """자막이 없는 영상을 음성 다운로드 → 텍스트 변환한다."""
    transcripts_path = DATA_DIR / f"{channel_name}_transcripts.json"
    with open(transcripts_path, encoding="utf-8") as f:
        videos = json.load(f)

    needs_whisper = [v for v in videos if v.get("transcript") is None]
    print(f"  자막 없는 영상: {len(needs_whisper)}개 / 전체 {len(videos)}개")

    for i, video in enumerate(needs_whisper):
        video_id = video["video_id"]
        title = video["title"][:50]
        print(f"\n  [{i + 1}/{len(needs_whisper)}] {title}...")

        # 1. 음성 다운로드
        print(f"    다운로드 중...", end=" ", flush=True)
        audio_path = download_audio(video_id)
        if not audio_path:
            print("실패")
            video["whisper_transcript"] = None
            video["whisper_tickers"] = []
            continue
        size_mb = audio_path.stat().st_size / (1024 * 1024)
        print(f"OK ({size_mb:.1f}MB)")

        # 2. Whisper 텍스트 변환
        print(f"    Whisper 변환 중...", end=" ", flush=True)
        transcript = transcribe_audio(audio_path)
        if transcript:
            video["whisper_transcript"] = transcript
            video["whisper_tickers"] = sorted(extract_tickers(transcript))
            print(f"OK ({len(transcript)}자, 티커: {video['whisper_tickers']})")
        else:
            video["whisper_transcript"] = None
            video["whisper_tickers"] = []
            print("실패")

        # 3. 오디오 파일 삭제 (디스크 절약)
        audio_path.unlink(missing_ok=True)

    return videos


def generate_final_report(all_results: dict):
    """최종 티커 요약 리포트를 생성한다."""
    print(f"\n{'='*60}")
    print("최종 종목 티커 요약 (제목 + 자막API + Whisper)")
    print(f"{'='*60}")

    grand_summary = {}

    for channel_name, videos in all_results.items():
        all_tickers: dict[str, list] = {}

        for video in videos:
            # 모든 소스에서 티커 수집
            sources = set()
            sources.update(video.get("tickers", []))
            sources.update(video.get("transcript_tickers", []))
            sources.update(video.get("whisper_tickers", []))

            for t in sources:
                if t not in all_tickers:
                    all_tickers[t] = []
                all_tickers[t].append({
                    "video_id": video["video_id"],
                    "title": video["title"],
                    "date": video["published_at"],
                })

        sorted_tickers = sorted(all_tickers.items(), key=lambda x: -len(x[1]))

        print(f"\n[{channel_name}] 총 {len(videos)}개 영상")
        print(f"  발견된 종목: {len(all_tickers)}개")
        for ticker, mentions in sorted_tickers:
            dates = [m["date"][:10] for m in mentions]
            print(f"  {ticker:6s} — {len(mentions):3d}회 ({dates[0]} ~ {dates[-1]})")

        grand_summary[channel_name] = {
            ticker: {
                "count": len(mentions),
                "first_mention": mentions[0]["date"],
                "last_mention": mentions[-1]["date"],
                "videos": mentions,
            }
            for ticker, mentions in sorted_tickers
        }

    # JSON 저장
    summary_path = DATA_DIR / "final_ticker_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(grand_summary, f, ensure_ascii=False, indent=2)
    print(f"\n최종 요약 저장: {summary_path}")


def main():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    all_results = {}

    for channel_name in ["t3chfeed", "Allbareun"]:
        print(f"\n{'='*60}")
        print(f"Whisper 파이프라인: {channel_name}")
        print(f"{'='*60}")

        videos = process_videos(channel_name)
        all_results[channel_name] = videos

        # 결과 저장 (기존 transcripts 파일 업데이트)
        output_path = DATA_DIR / f"{channel_name}_transcripts.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(videos, f, ensure_ascii=False, indent=2)
        print(f"\n저장: {output_path}")

    generate_final_report(all_results)


if __name__ == "__main__":
    main()
