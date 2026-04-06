# 주식 데이터 API 가이드

## 후보 API 비교

| API | 무료 티어 | 재무 데이터 | 히스토리 | 스크리너 | Python 라이브러리 |
|-----|-----------|-------------|----------|----------|------------------|
| **Financial Modeling Prep** | 250 req/day | 30년+ | 일봉 무제한 | 있음 | `requests` |
| **Alpha Vantage** | 25 req/day | 제한적 | 20년+ | 없음 | `alpha_vantage` |
| **Yahoo Finance** | 무제한 (비공식) | 기본 | 20년+ | 없음 | `yfinance` |
| **Polygon.io** | 5 req/min | 있음 | 2년 (무료) | 없음 | `polygon` |

## autoresearch에 필요한 데이터

### 스크리닝 기준용 (train.py가 사용)
- 매출 (revenue), 매출 성장률
- 순이익 (net income), EPS
- PER, PBR, PSR
- 시가총액 (market cap)
- 섹터/산업 분류
- 애널리스트 커버리지 수

### 백테스트용 (evaluate.py가 사용)
- 일별 종가 (adjusted close)
- S&P 500 (SPY) 일별 종가 (벤치마크)
- 과거 재무제표 (시점별 — look-ahead bias 방지)

## 핵심 주의사항

### Look-ahead bias
```
잘못된 방법: 2024년 재무제표로 2023년 종목을 고름 (미래 정보 사용)
올바른 방법: 2023년 초에 사용 가능했던 2022년 재무제표로 2023년 종목을 고름
```

### Survivorship bias
```
잘못된 방법: 현재 상장된 종목만으로 백테스트 (망한 종목 제외)
올바른 방법: 해당 시점에 상장되었던 모든 종목으로 백테스트
```

## yfinance 빠른 시작 (무료, 설치 간단)

```python
import yfinance as yf

# 종목 정보
stock = yf.Ticker("TSLA")
info = stock.info  # PER, 시총, 섹터 등
financials = stock.financials  # 재무제표
history = stock.history(period="5y")  # 5년 일봉

# 여러 종목 한번에
tickers = yf.Tickers("TSLA AAPL NVDA")

# S&P 500 구성종목 리스트는 별도 소스 필요 (Wikipedia 등)
```

## Financial Modeling Prep (FMP) 빠른 시작

```python
import requests

API_KEY = "your_key"
BASE = "https://financialmodelingprep.com/api/v3"

# 스크리너
r = requests.get(f"{BASE}/stock-screener?marketCapMoreThan=1000000000&sector=Technology&apikey={API_KEY}")
stocks = r.json()

# 재무제표
r = requests.get(f"{BASE}/income-statement/TSLA?period=annual&apikey={API_KEY}")
income = r.json()

# 히스토리 가격
r = requests.get(f"{BASE}/historical-price-full/TSLA?apikey={API_KEY}")
prices = r.json()
```
