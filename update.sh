#!/usr/bin/env bash
# 원본 데이터 → data.json 재생성 → GitHub로 푸시 (사이트 자동 반영, 열린 탭 30초 내 자동 새로고침)
set -e
cd "$(dirname "$0")"
echo "▶ data.json 재생성..."
python3 regen.py
echo "▶ 푸시..."
git add data.json
git -c user.email="dltjrud040524@gmail.com" -c user.name="leeseoyang" commit -q -m "data refresh" || { echo "변경 없음"; exit 0; }
git push -q
echo "✅ 완료 — 1~2분 뒤 https://leeseoyang.github.io/korean-ddi-kg/ 반영"
