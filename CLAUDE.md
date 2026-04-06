# smallcap000

AI 기반 주식 종목 발굴 시스템. 소형주/성장주 스크리닝 + autoresearch 최적화.

## 프로젝트 목적

- 미국 주식 시장에서 장기 보유(long) 목적의 유망 종목 발굴
- AI/autoresearch로 스크리닝 기준 최적화
- 사용자는 TSLA, BTC 같은 우상향 확신 종목에 장기 투자하는 스타일

## 기술 스택

- Python (pandas, numpy)
- 주식 데이터 API (Financial Modeling Prep, Alpha Vantage 등)
- autoresearch 패턴으로 스크리닝 기준 최적화

## 핵심 원칙 (MoonShot 프로젝트에서 배운 것)

1. **walk-forward 평가 필수** — 단일 기간 백테스트는 과적합 (v1에서 alpha +10.25% → 5년 검증 -30.82%로 실증)
2. **autoresearch는 자율 탐색** — 사람이 수동으로 파라미터만 바꾸면 효과 없음. AI 에이전트에게 구조 변경 자유를 줘야 함
3. **실험 횟수 30-50회 제한** — 과적합 방지
4. **메트릭은 단일 숫자** — alpha (포트폴리오 수익률 - 벤치마크 수익률)

## 참조 문서

- [docs/autoresearch.md](docs/autoresearch.md) — autoresearch 패턴 + MoonShot 실험 결과
- [docs/code-convention.yaml](docs/code-convention.yaml) — 코드 컨벤션
- [docs/adr.yaml](docs/adr.yaml) — 아키텍처 결정 기록
