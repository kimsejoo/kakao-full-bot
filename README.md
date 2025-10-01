# Kakao Channel Chatbot - 출석체크/점심추천/가위바위보 포함 버전

카카오 i 오픈빌더용 스킬 서버(웹훅)입니다. 기능:
- ✅ 출석체크(월 누적 수 카운트, SQLite)
- 🍱 점심 메뉴 추천(카테고리별 랜덤)
- ✌️ 가위바위보 미니게임

## 실행
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```
- `http://localhost:8000/health` 헬스체크
- 로컬 개발 시 `ngrok http 8000`으로 외부 URL 발급 → 오픈빌더 스킬 URL에 등록

## 연동 포인트
- 스킬 서버 URL: `POST https://<your-host>/skill`
- (선택) 오픈빌더 요청 헤더에 `X-Verify-Token: <VERIFY_TOKEN>` 추가 → 서버 `.env`와 동일

## 트리거 예시(오픈빌더 사용자 발화)
- '메뉴', '도움말'
- '출석', '출첵'
- '점심', '메뉴', '한식/중식/일식/분식/아시아/양식'
- '가위바위보' 또는 '가위/바위/보'

## 확장 팁
- attendance 테이블에 `streak` 계산 컬럼 추가
- 관리자 커맨드(예: '출석 랭킹') 추가
- Kakao 템플릿(`basicCard`, `listCard`, `carousel`)로 UI 확장
