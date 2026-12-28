#!/usr/bin/env python3
"""Fetch public WordPress posts from soukeigyakuten.jp and publish a compact digest."""
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

API = "https://soukeigyakuten.jp/wp-json/wp/v2/posts"
OUT = Path("data/reference-digest.json")

RULES = [
    (("英語", "英文", "英単語", "英文法", "英熟語", "英語長文", "英検"), "英語", "英語学習法（早慶向けの出題・対策は筑波大と別扱い）",
     "記事の方法を一度に全部取り入れず、今使っている単語・文法・英文解釈・長文教材のうち該当する1つで試す。翌日に何も見ず再現できるか確認する。",
     "英語学習の方法として応用可能。早慶固有の出題対策は筑波大学対策に転用しない。"),
    (("数学", "数学勉強", "数学の参考書"), "数学", "数学の学習法（志望校固有情報ではない）",
     "例題の解説を読んだら閉じて自力で解き直し、数日後に再演習する。解法の選択理由まで説明できるか記録する。",
     "学習プロセスのみ参考にする。筑波大の出題傾向・必要範囲は大学公式情報で別途確認する。"),
    (("物理", "化学", "理科", "生物"), "理科", "理科学習法（志望校固有情報ではない）",
     "用語暗記だけで終えず、原理を図や言葉で説明してから基本問題を解く。間違いは知識不足・原理理解・計算に分類する。",
     "理科の学習習慣として応用可能。筑波大の科目・配点情報とは区別する。"),
    (("勉強計画", "参考書ルート", "勉強法", "学習法", "復習", "集中", "メンタル", "スマホ"), "学習計画・習慣", "一般的な学習法（早慶向けの入試情報とは区別）",
     "記事から実行可能な行動を1つ選び、1週間だけ試す。学習記録で実施回数と理解度を振り返り、続けるか判断する。",
     "学習習慣の改善に限って応用する。早慶の入試方式・科目・出題情報を筑波大に当てはめない。"),
]
def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()
def label(post):
    title = clean(post.get("title", {}).get("rendered", ""))
    excerpt = clean(post.get("excerpt", {}).get("rendered", ""))
    text = title + " " + excerpt
    for words, category, scope, advice, note in RULES:
        if any(w in text for w in words):
            return category, scope, advice, note
    return "その他", "早慶逆転塾の記事（筑波大の入試情報ではありません）", "本文を読み、現在の学習課題に直接関係する行動を1つだけ選ぶ。根拠や対象者を確認し、合わない方法は採用しない。", "早慶向けの入試情報と筑波大学の入試情報は混同せず、学習法として使える部分だけを検討する。"

req = Request(API + "?per_page=60&orderby=modified&order=desc&_fields=date,modified,link,title,excerpt", headers={"User-Agent":"StudyOSReferenceDigest/1.0"})
with urlopen(req, timeout=30) as res:
    posts = json.load(res)
articles = []
for p in posts:
    title = clean(p.get("title", {}).get("rendered", ""))
    excerpt = clean(p.get("excerpt", {}).get("rendered", ""))
    category, scope, advice, note = label(p)
    articles.append({
        "title": title, "published": (p.get("date") or "")[:10],
        "modified": (p.get("modified") or "")[:10], "url": p.get("link", ""),
        "category_label": category, "exam_scope": scope,
        "summary": excerpt[:420] if excerpt else "公式記事の本文を確認してください。本文未取得のため、内容を推測していません。",
        "excerpt": excerpt[:420], "study_application": advice, "tsukuba_note": note
    })
OUT.parent.mkdir(parents=True, exist_ok=True)
checked_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="minutes")
if OUT.exists():
    try:
        previous = json.loads(OUT.read_text(encoding="utf-8"))
        if previous.get("articles") == articles:
            checked_at = previous.get("checked_at", checked_at)
    except (ValueError, OSError):
        pass
payload = {"source":"https://soukeigyakuten.jp/", "checked_at":checked_at, "articles":articles}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Updated {len(articles)} article records")
