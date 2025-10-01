#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kakao Channel Chatbot - "출석체크 / 점심메뉴추천 / 가위바위보" 포함 버전
- Flask + SQLite (파일: data/bot.db)
- Kakao i Open Builder v2 응답 포맷 사용
"""
import os
import sys
import json
import random
import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Tuple
from flask import Flask, request, jsonify
from datetime import datetime, date
try:
    # Python 3.9+
    from zoneinfo import ZoneInfo
    KST = ZoneInfo("Asia/Seoul")
except Exception:
    KST = None

APP_NAME = os.getenv("APP_NAME", "kakao-full-bot")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")  # Optional header check
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "bot.db"

# ---------- Flask ----------
app = Flask(__name__)

# ---------- DB ----------
def db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = db_conn()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        user_name TEXT,
        d TEXT NOT NULL,       -- YYYY-MM-DD (KST)
        created_at TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------- Kakao helpers ----------
def kakao_simple_text(text: str) -> Dict[str, Any]:
    return {
        "version": "2.0",
        "template": {
            "outputs": [
                {"simpleText": {"text": text}}
            ]
        }
    }

def _looks_like_uuid(s: str) -> bool:
    return isinstance(s, str) and (len(s) >= 32 and s.count("-") >= 1)

def kakao_quick_replies(mapping: Dict[str, str]) -> List[Dict[str, Any]]:
    replies = []
    for label, target in mapping.items():
        item = {"label": label}
        if _looks_like_uuid(target):
            item.update({"action": "block", "blockId": target})
        else:
            item.update({"action": "message", "messageText": target})
        replies.append(item)
    return replies

def kakao_response(text: str, quicks: Dict[str, str] = None) -> Dict[str, Any]:
    payload = kakao_simple_text(text)
    if quicks:
        payload["template"]["quickReplies"] = kakao_quick_replies(quicks)
    return payload

def now_kst() -> datetime:
    if KST:
        return datetime.now(KST)
    return datetime.utcnow()

def today_kst_str() -> str:
    n = now_kst()
    return n.strftime("%Y-%m-%d")

# ---------- Features ----------
# 1) 출석체크
def mark_attendance(user_id: str, user_name: str | None) -> Tuple[bool, int]:
    """Returns (is_new, count_this_month)"""
    conn = db_conn()
    cur = conn.cursor()
    d = today_kst_str()
    # already?
    cur.execute("SELECT 1 FROM attendance WHERE user_id=? AND d=?", (user_id, d))
    if cur.fetchone():
        # count this month
        ym = d[:7]  # YYYY-MM
        cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE user_id=? AND substr(d,1,7)=?", (user_id, ym))
        cnt = cur.fetchone()["c"]
        conn.close()
        return (False, cnt)
    # insert
    cur.execute(
        "INSERT INTO attendance(user_id, user_name, d, created_at) VALUES (?,?,?,?)",
        (user_id, user_name, d, now_kst().isoformat())
    )
    conn.commit()
    ym = d[:7]
    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE user_id=? AND substr(d,1,7)=?", (user_id, ym))
    cnt = cur.fetchone()["c"]
    conn.close()
    return (True, cnt)

# 2) 점심 메뉴 추천
MENUS = {
    "한식": ["김치찌개", "된장찌개", "비빔밥", "불고기", "칼국수", "냉면", "제육덮밥", "순대국", "국밥", "김밥+라면"],
    "중식": ["짜장면", "짬뽕", "탕수육", "마라탕", "마라샹궈", "볶음밥", "꿔바로우"],
    "일식": ["초밥", "돈카츠", "가츠동", "규동", "우동", "라멘", "사케동"],
    "분식": ["떡볶이", "순대", "튀김 모듬", "라볶이", "김밥", "쫄면"],
    "아시아": ["쌀국수", "팟타이", "분짜", "카오만가이", "나시고랭"],
    "양식": ["파스타", "리소토", "스테이크", "피자", "샐러드", "버거"],
}
ALL_MENUS = [m for v in MENUS.values() for m in v]

def pick_menu(category: str | None = None) -> str:
    if category and category in MENUS:
        return random.choice(MENUS[category])
    return random.choice(ALL_MENUS)

# 3) 가위바위보
RPS = ["가위", "바위", "보"]
def rps_play(user_choice: str) -> Tuple[str, str]:
    bot = random.choice(RPS)
    u = user_choice
    if u == bot:
        result = "비겼다! 🤝"
    elif (u == "가위" and bot == "보") or (u == "바위" and bot == "가위") or (u == "보" and bot == "바위"):
        result = "이겼다! 🎉"
    else:
        result = "졌다! 😅"
    return bot, result

# ---------- Routes ----------
@app.get("/health")
def health():
    return jsonify({"ok": True, "app": APP_NAME, "time_kst": now_kst().isoformat()})

@app.post("/skill")
def skill():
    if VERIFY_TOKEN:
        client_token = request.headers.get("X-Verify-Token", "")
        if client_token != VERIFY_TOKEN:
            return jsonify({"error": "unauthorized"}), 401

    try:
        body = request.get_json(force=True, silent=False)
    except Exception as e:
        return jsonify(kakao_response("요청 형식이 올바르지 않아요.")), 200

    if DEBUG:
        print("=== Incoming ===", file=sys.stderr)
        print(json.dumps(body, ensure_ascii=False, indent=2), file=sys.stderr)

    user_req = body.get("userRequest", {}) or {}
    utter = (user_req.get("utterance") or "").strip()
    user = user_req.get("user", {}) or {}
    user_id = str(user.get("id") or "")
    props = user.get("properties") or {}
    nickname = props.get("nickname") or props.get("plusfriendUserKey") or ""

    # normalize
    u = utter.lower()

    # --- Router ---
    if u in {"help", "도움말"}:
        txt = (
            "도움말 📌\n"
            "- 출석체크: '출석' 또는 '출첵'\n"
            "- 점심메뉴추천: '점심', '메뉴', '한식/중식/일식/분식/아시아/양식'\n"
            "- 가위바위보: '가위', '바위', '보' 중 하나 보내기\n"
            "- 메인 메뉴: '메뉴'"
        )
        resp = kakao_response(txt, {"메뉴": "메뉴", "점심 추천": "점심", "출석": "출석"})
    elif u in {"menu", "메뉴"}:
        resp = kakao_response(
            "무엇을 해볼까요?",
            {"출석": "출석", "점심 추천": "점심", "가위바위보": "가위바위보", "도움말": "도움말"}
        )

    # 출석체크
    elif ("출석" in u) or ("출첵" in u):
        is_new, cnt = mark_attendance(user_id, nickname)
        d = today_kst_str()
        if is_new:
            txt = f"✅ {d} 출석 완료! 이번 달 {cnt}번째 출석이에요."
        else:
            txt = f"🙌 {d} 이미 출석했어요! 이번 달 누적 {cnt}회."
        resp = kakao_response(txt, {"메뉴": "메뉴", "점심 추천": "점심"})

    # 점심 추천
    elif ("점심" in u) or ("메뉴" in u) or any(cat in u for cat in MENUS.keys()):
        cat = None
        for c in MENUS.keys():
            if c in u:
                cat = c; break
        choice = pick_menu(cat)
        if cat:
            txt = f"오늘 {cat} 어때요? 👉 {choice}"
        else:
            txt = f"오늘은 이거! 👉 {choice}\n(원하면 '한식', '중식'처럼 말해줘요)"
        resp = kakao_response(txt, {"다시 추천": "점심", "한식": "한식", "중식": "중식", "일식": "일식", "분식": "분식", "아시아": "아시아", "양식": "양식", "메뉴": "메뉴"})

    # 가위바위보
    elif ("가위바위보" in u) or (u in {"가위", "바위", "보"}):
        if u in {"가위", "바위", "보"}:
            bot, result = rps_play(u)
            txt = f"나는 '{bot}'!  {result}\n한 판 더?"
        else:
            txt = "가위·바위·보 중에 하나를 보내줘!"
        resp = kakao_response(txt, {"가위": "가위", "바위": "바위", "보": "보", "메뉴": "메뉴"})

    else:
        # fallback echo
        txt = f"[에코] {utter or '무엇을 할까요?'}"
        resp = kakao_response(txt, {"메뉴": "메뉴", "도움말": "도움말"})

    if DEBUG:
        print("=== Outgoing ===", file=sys.stderr)
        print(json.dumps(resp, ensure_ascii=False, indent=2), file=sys.stderr)
    return jsonify(resp), 200

if __name__ == "__main__":
    from waitress import serve
    port = int(os.getenv("PORT", "8000"))
    # waitress를 기본 서버로 (운영 안정성). 개발 중엔 flask run도 OK.
    serve(app, host="0.0.0.0", port=port)
