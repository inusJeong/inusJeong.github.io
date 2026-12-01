"""6단계 · 리포트 조립: 웹 리포트(HTML)와 카카오톡 요약(200자)을 만든다.

카카오톡 "나에게 보내기" 텍스트는 200자 제한이 있어 전체 리포트가 들어가지 않는다.
그래서 역할을 나눈다:  카톡 = 알림 + 오늘의 헤드라인,  웹 페이지 = 전체 리포트.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from html import escape

from .config import DOCS
from .models import Story

WEEKDAYS = "월화수목금토일"
KAKAO_LIMIT = 200


def date_label(d: datetime) -> str:
    return f"{d.month}월 {d.day}일 {WEEKDAYS[d.weekday()]}요일"


def source_label(sources: list[str]) -> str:
    if not sources:
        return ""
    return sources[0] if len(sources) == 1 else f"{sources[0]} 외 {len(sources) - 1}곳"


# ── 카카오톡 ─────────────────────────────────────────────────

def kakao_text(cfg: dict, now: datetime, stories: dict[str, list[Story]], terms: list[dict],
               vocab: dict | None = None, bible: dict | None = None, talk: dict | None = None,
               lamp: list[dict] | None = None) -> str:
    """카톡 200자는 뉴스가 우선. 공부 코너는 맨 끝에 한 줄로 요약하고, 자리가 모자라면 그 줄부터 줄인다."""
    head = f"📰 {now.month}/{now.day}({WEEKDAYS[now.weekday()]}) {cfg['report']['title']}"

    # 카테고리별 대표 헤드라인 → 자리가 남으면 두 번째 헤드라인까지
    first, second = [], []
    for cat in cfg["categories"]:
        items = stories.get(cat["id"]) or []
        if items:
            first.append(f"{cat['emoji']} {items[0].short}")
        if len(items) > 1:
            second.append(f"{cat['emoji']} {items[1].short}")

    # 공부 코너는 "뭐가 왔는지"만 짧게
    corners = []
    if terms:
        corners.append(f"📘 용어 {len(terms)}")
    if vocab:
        corners.append(f"📝 토익 D{vocab['day']}")
    if bible:
        corners.append(f"📖 암송 D{bible['day']}")
    for t in (lamp or []):
        corners.append(f"📖 {t['name'].replace(' 암송', '')} D{t['day']}")
    if talk:
        corners.append(f"💬 회화 D{talk['day']}")

    def assemble(news: list[str], corner_parts: list[str]) -> str:
        tail = [" · ".join(corner_parts)] if corner_parts else []
        return "\n".join([head, *news, *tail])

    news = list(first)
    # 1) 코너 줄을 포함해 대표 헤드라인이 다 들어가는지
    while news and len(assemble(news, corners)) > KAKAO_LIMIT:
        if corners:
            corners.pop()          # 뉴스보다 코너를 먼저 줄인다
        else:
            news.pop()
    # 2) 남는 자리에 두 번째 헤드라인을 채운다
    for extra in second:
        if len(assemble(news + [extra], corners)) <= KAKAO_LIMIT:
            news.append(extra)
    return assemble(news, corners)[:KAKAO_LIMIT]


# ── 웹 리포트 ────────────────────────────────────────────────

CSS = """
:root{--bg:#f6f5f2;--card:#fff;--ink:#1d1d1f;--sub:#6b6b70;--line:#e7e5e0;--accent:#2f6fed;
--why-bg:#eef3ff;--why-ink:#1f3f8f;--chip:#f0efeb;--warn:#b35c00}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#141416;--card:#1e1e21;--ink:#ececef;
--sub:#9a9aa2;--line:#2c2c30;--accent:#7aa2ff;--why-bg:#1d2740;--why-ink:#b9ccff;--chip:#2a2a2e;--warn:#ffb366}}
:root[data-theme="dark"]{--bg:#141416;--card:#1e1e21;--ink:#ececef;--sub:#9a9aa2;--line:#2c2c30;--accent:#7aa2ff;
--why-bg:#1d2740;--why-ink:#b9ccff;--chip:#2a2a2e;--warn:#ffb366}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 Pretendard,-apple-system,BlinkMacSystemFont,
"Apple SD Gothic Neo","Noto Sans KR",sans-serif;-webkit-text-size-adjust:100%;word-break:keep-all;overflow-wrap:anywhere}
.wrap{max-width:680px;margin:0 auto;padding:0 16px 64px}
header{padding:32px 0 12px}
.date{color:var(--sub);font-size:14px;font-weight:600}
h1{font-size:26px;line-height:1.3;margin:4px 0 6px;letter-spacing:-.02em}
.meta{color:var(--sub);font-size:14px}
.tabs{position:sticky;top:0;z-index:6;background:var(--bg);display:flex;gap:4px;padding:8px 0 0;border-bottom:1px solid var(--line)}
.tabs button{flex:1;font:inherit;font-size:15px;font-weight:700;color:var(--sub);background:none;border:0;
border-bottom:3px solid transparent;padding:8px 0 9px;cursor:pointer}
.tabs button.on{color:var(--ink);border-bottom-color:var(--accent)}
.hint{text-align:center;color:var(--sub);font-size:12px;margin:6px 0 0}
nav{position:sticky;top:48px;z-index:5;background:var(--bg);display:flex;gap:6px;overflow-x:auto;padding:10px 0;
scrollbar-width:none;border-bottom:1px solid var(--line)}
nav::-webkit-scrollbar{display:none}
nav a{flex:none;text-decoration:none;color:var(--ink);background:var(--chip);border-radius:999px;padding:6px 12px;font-size:14px;font-weight:600}
.brief{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin:20px 0 8px}
.brief h2{font-size:15px;margin:0 0 8px;color:var(--sub)}
.brief ol{margin:0;padding-left:0;list-style:none}
.brief li{padding:5px 0;border-top:1px dashed var(--line)}
.brief li:first-child{border-top:0}
.brief a{color:var(--ink);text-decoration:none}
section{scroll-margin-top:110px;margin-top:28px}
section>h2{font-size:19px;margin:0 0 12px;letter-spacing:-.01em}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px;margin-bottom:12px}
.card h3{font-size:18px;line-height:1.4;margin:0 0 8px;letter-spacing:-.01em}
.what{margin:0 0 8px}
.card ul{margin:0 0 12px;padding-left:20px}
.card li{margin:3px 0}
.why{background:var(--why-bg);color:var(--why-ink);border-radius:10px;padding:10px 12px;font-size:15px;margin-bottom:12px}
.why b{display:block;font-size:13px;margin-bottom:2px}
.foot{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:14px;color:var(--sub)}
.foot a{color:var(--accent);font-weight:600;text-decoration:none;white-space:nowrap}
.plain{color:var(--warn);font-size:13px;margin-bottom:6px}
.term .field{display:inline-block;font-size:12px;font-weight:700;color:var(--sub);background:var(--chip);border-radius:6px;padding:2px 8px;margin-bottom:6px}
.term h3{margin-bottom:2px}
.term .ko{color:var(--sub);font-size:15px;margin-bottom:8px}
.term p{margin:0 0 6px}
.term .ex{font-size:15px;color:var(--sub)}
details{margin-top:36px;color:var(--sub);font-size:14px}
details table{border-collapse:collapse;width:100%;font-size:13px;margin-top:8px}
details td{padding:3px 6px;border-bottom:1px solid var(--line)}
.links{margin-top:20px;font-size:14px}
.links a{color:var(--accent)}
.archive a{display:block;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;
margin-bottom:8px;color:var(--ink);text-decoration:none}
.archive small{display:block;color:var(--sub)}
.prog{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 18px;margin:20px 0 8px}
.prog b{font-size:17px}
.bar{height:8px;background:var(--chip);border-radius:99px;margin-top:10px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--accent);border-radius:99px}
.tools{display:flex;gap:8px;margin:14px 0 4px}
.tools button{font:inherit;font-size:14px;font-weight:600;color:var(--ink);background:var(--chip);border:0;border-radius:999px;padding:7px 14px;cursor:pointer}
.w{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin-bottom:8px;cursor:pointer}
.w .top{display:flex;align-items:center;gap:8px}
.w .en{font-size:18px;font-weight:700;letter-spacing:-.01em}
.w .pos{font-size:12px;color:var(--sub);background:var(--chip);border-radius:6px;padding:1px 6px}
.w .say{margin-left:auto;background:none;border:0;font-size:18px;cursor:pointer;padding:0 2px}
.w .mean{margin-top:4px}
.w .col{font-size:14px;color:var(--sub);margin-top:2px}
.w.lc .col{color:var(--ink);font-size:15px}
.masked .w:not(.show) .mean{filter:blur(6px);user-select:none}
.masked .w:not(.show) .col .ko{filter:blur(5px)}
.rv h3{font-size:15px;color:var(--sub);margin:22px 0 8px}
.card.v .top{display:flex;align-items:center;gap:8px}
.card.v .ref{font-size:15px;font-weight:800;color:var(--accent)}
.card.v .lv{font-size:12px;color:var(--sub)}
.card.v .vt{margin:6px 0 0;font-size:15px;line-height:1.7}
.masked .card.v:not(.show) .vt{filter:blur(6px);user-select:none}
.card.qa .q{margin:0 0 6px;font-weight:700}
.card.qa .a{margin:0}
.card.qa .refs{margin:6px 0 0;font-size:13px;color:var(--sub)}
.masked .card.qa:not(.show) .a,.masked .card.qa:not(.show) .refs{filter:blur(6px);user-select:none}
.card.pat .form{font-size:20px;font-weight:800;letter-spacing:-.01em}
.card.pat .pko{color:var(--sub);margin:2px 0 8px}
.card.pat .note{margin:0 0 10px;font-size:14px}
.card.pat ul.ex{margin:0;padding:0;list-style:none}
.card.pat ul.ex li{padding:8px 0;border-top:1px dashed var(--line)}
.card.pat .en{font-weight:600}
.card.pat .ko{display:block;color:var(--sub);font-size:14px;margin-top:2px}
.card.dlg p{margin:0 0 10px}
.card.dlg b{display:inline-block;min-width:20px;color:var(--sub);font-size:13px}
.card.dlg .ko{display:block;color:var(--sub);font-size:14px;margin:2px 0 0 20px}
.card.tip{font-size:15px;line-height:1.7}
.say{background:none;border:0;font-size:16px;cursor:pointer;padding:0 4px}
.subtabs{display:flex;gap:6px;overflow-x:auto;margin:0 0 12px;scrollbar-width:none}
.subtabs::-webkit-scrollbar{display:none}
.subtabs button{flex:none;font:inherit;font-size:14px;font-weight:700;color:var(--sub);background:var(--chip);
border:0;border-radius:999px;padding:8px 14px;cursor:pointer}
.subtabs button.on{background:var(--accent);color:#fff}
"""

HEAD = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.min.css">
<style>{css}</style></head><body><div class="wrap">"""


def _story_card(s: Story) -> str:
    link = f'<a href="{escape(s.url)}" target="_blank" rel="noopener">원문 ↗</a>'
    foot = f'<div class="foot"><span>{escape(source_label(s.sources))}</span>{link}</div>'
    if not s.summarized:
        return (f'<article class="card"><div class="plain">요약 없이 제목만 표시</div>'
                f'<h3>{escape(s.headline)}</h3>{foot}</article>')
    points = "".join(f"<li>{escape(p)}</li>" for p in s.points)
    return (f'<article class="card"><h3>{escape(s.headline)}</h3>'
            f'<p class="what">{escape(s.what)}</p><ul>{points}</ul>'
            f'<div class="why"><b>왜 중요한가</b>{escape(s.why)}</div>{foot}</article>')


def _term_card(t: dict) -> str:
    return (f'<article class="card term"><span class="field">{escape(t["field"])}</span>'
            f'<h3>{escape(t["term"])}</h3><div class="ko">{escape(t["ko"])}</div>'
            f'<p>{escape(t["definition"])}</p><p class="ex">예) {escape(t["example"])}</p></article>')


def _word(w: dict) -> str:
    """RC 단어는 단어 발음을, LC 표현은 예문 전체를 읽어준다 (듣기 연습)."""
    lc = "ex" in w
    line = w["ex"] if lc else w["col"]
    spoken = re.sub(r"\s*\([^()]*\)$", "", line) if lc else w["w"]
    # "comply with rules (규칙을 준수하다)" → 영어 부분과 뜻 부분을 나눠 뜻만 가릴 수 있게
    col = re.sub(r"\(([^()]*)\)$", r'<span class="ko">(\1)</span>', escape(line))
    tag = w["part"] if lc else w["pos"]
    return (f'<div class="w{" lc" if lc else ""}"><div class="top"><span class="en">{escape(w["w"])}</span>'
            f'<span class="pos">{escape(tag)}</span>'
            f'<button class="say" data-say="{escape(spoken)}" aria-label="듣기">🔊</button></div>'
            f'<div class="mean">{escape(w["ko"])}</div><div class="col">{col}</div></div>')


def _toeic_panel(v: dict, vocab_url: str = "") -> str:
    pct = round(100 * (v["day"] - 1) / v["total_days"])
    rnd = f" · {v['round']}회독" if v["round"] > 1 else ""
    out = [f'<div class="prog"><b>Day {v["day"]} / {v["total_days"]} · {escape(v["theme"])}</b>'
           f'<div class="meta">토익 900 과정{rnd} · 지금까지 {v["learned"]}단어</div>'
           f'<div class="bar"><i style="width:{pct}%"></i></div></div>']
    if vocab_url:
        out.append(f'<div class="links" style="margin:0 0 14px"><a href="{escape(vocab_url)}">'
                   '📚 지난 일차 복습 · 🎯 랜덤 모의고사 →</a></div>')
    out.append(f'<section class="nw"><h2>🎧 LC {len(v["lc"])} — 🔊로 먼저 듣고 뜻 떠올리기</h2>'
               '<div class="tools"><button data-mask>뜻 가리고 테스트</button></div>'
               + "".join(_word(w) for w in v["lc"]) + '</section>')
    out.append(f'<section class="nw"><h2>📖 RC {len(v["rc"])} — 짝꿍 표현으로 외우기</h2>'
               '<div class="tools"><button data-mask>뜻 가리고 테스트</button></div>'
               + "".join(_word(w) for w in v["rc"]) + '</section>')
    if v["reviews"]:
        groups = "".join(f'<h3>{escape(r["label"])} · Day {r["day"]} {escape(r["theme"])}</h3>'
                         + "".join(_word(w) for w in r["lc"] + r["rc"]) for r in v["reviews"])
        out.append('<section class="rv masked"><h2>🔁 복습 — 뜻을 떠올린 뒤 눌러서 확인</h2>'
                   '<div class="tools"><button data-mask>뜻 모두 보기</button></div>' + groups + '</section>')
    return "".join(out)


SCRIPT = """<script>
(function(){
  var tabs=[].slice.call(document.querySelectorAll('.tabs button')),ids=tabs.map(function(b){return b.dataset.tab});
  function show(id){
    if(ids.indexOf(id)<0)id=ids[0];
    tabs.forEach(function(b){b.classList.toggle('on',b.dataset.tab===id)});
    ids.forEach(function(x){document.getElementById('p-'+x).hidden=(x!==id)});
    if(location.hash!=='#'+id)history.replaceState(null,'','#'+id);
    window.scrollTo(0,0);
  }
  tabs.forEach(function(b){b.onclick=function(){show(b.dataset.tab)}});
  show(location.hash.slice(1));
  // 좌우로 밀어서 탭 전환 (가로 스크롤 영역에서 시작한 터치는 제외)
  var x0=null,y0=0;
  document.addEventListener('touchstart',function(e){
    x0=e.target.closest('nav')?null:e.touches[0].clientX;y0=e.touches[0].clientY},{passive:true});
  document.addEventListener('touchend',function(e){
    if(x0===null)return;var dx=e.changedTouches[0].clientX-x0,dy=e.changedTouches[0].clientY-y0;x0=null;
    if(Math.abs(dx)<70||Math.abs(dx)<Math.abs(dy)*1.5)return;
    var cur=ids.indexOf((tabs.filter(function(b){return b.classList.contains('on')})[0]||tabs[0]).dataset.tab);
    var nxt=cur+(dx<0?1:-1);if(nxt>=0&&nxt<ids.length)show(ids[nxt]);
  },{passive:true});
  document.addEventListener('click',function(e){
    var sub=e.target.closest('[data-sub]');
    if(sub){
      var wrap=sub.closest('div').parentNode;
      wrap.querySelectorAll('[data-sub]').forEach(function(b){b.classList.toggle('on',b===sub)});
      wrap.querySelectorAll('[data-pane]').forEach(function(p){p.hidden=(p.dataset.pane!==sub.dataset.sub)});
      return;
    }
    var say=e.target.closest('[data-say]');
    if(say){e.stopPropagation();if(window.speechSynthesis){var u=new SpeechSynthesisUtterance(say.dataset.say);
      u.lang='en-US';u.rate=.9;speechSynthesis.cancel();speechSynthesis.speak(u)}return}
    var m=e.target.closest('[data-mask]');
    if(m){var sec=m.closest('section'),on=sec.classList.toggle('masked');
      sec.querySelectorAll('.w').forEach(function(w){w.classList.remove('show')});
      m.textContent=on?'뜻 모두 보기':'뜻 가리고 테스트';return}
    var w=e.target.closest('.w');if(w)w.classList.toggle('show');
  });
})();
</script>"""


def _verse_cards(verses: list[dict]) -> str:
    return "".join(
        f'<article class="card v"><div class="top"><span class="ref">{escape(v["ref"])}</span>'
        + (f'<span class="lv">{"★" * v.get("level", 0)}</span>' if v.get("level") else "")
        + f'</div><p class="vt">{escape(v["text"])}</p></article>' for v in verses)


def _lamp_section(t: dict) -> str:
    """등불노트 한 갈래의 오늘 분량."""
    pct = round(100 * (t["day"] - 1) / t["total_days"])
    rnd = f" · {t['round']}회독" if t["round"] > 1 else ""
    head = " / ".join(t["sections"])
    return (f'<div class="prog"><b>Day {t["day"]} / {t["total_days"]} · {escape(t["name"])}</b>'
            f'<div class="meta">{escape(head)}{rnd}</div>'
            f'<div class="bar"><i style="width:{pct}%"></i></div></div>'
            f'<section class="nw"><h2>📖 오늘의 암송 {len(t["verses"])}구절</h2>'
            '<div class="tools"><button data-mask>구절 가리고 외우기</button></div>'
            + _verse_cards(t["verses"]) + '</section>')


def _bible_panel(b: dict, url: str = "", show_link: bool = True) -> str:
    """성경암송: 오늘 구절 + 대본 문답 (뜻 가리기 대신 '구절 가리고 외우기')."""
    pct = round(100 * (b["day"] - 1) / b["total_days"])
    rnd = f" · {b['round']}회독" if b["round"] > 1 else ""
    out = [f'<div class="prog"><b>Day {b["day"]} / {b["total_days"]} · 일차 {b["lecture"]} {escape(b["lectureTitle"])}</b>'
           f'<div class="meta">{escape(" / ".join(b["sections"]))}{rnd}</div>'
           f'<div class="bar"><i style="width:{pct}%"></i></div></div>']
    if url and show_link:          # 하위 탭이 있으면 바깥에 링크가 따로 있으므로 생략
        out.append(f'<div class="links" style="margin:0 0 14px"><a href="{escape(url)}">'
                   '📖 일차별 전체 보기 · 🎯 암송 테스트 →</a></div>')

    out.append(f'<section class="nw"><h2>📖 오늘의 암송 {len(b["verses"])}구절</h2>'
               '<div class="tools"><button data-mask>구절 가리고 외우기</button></div>'
               + _verse_cards(b["verses"]) + '</section>')

    if b.get("qa"):
        qa = "".join(f'<article class="card qa"><p class="q">Q. {escape(x["q"])}</p>'
                     f'<p class="a">{escape(x["a"])}</p>'
                     + (f'<p class="refs">{escape(", ".join(x["refs"]))}</p>' if x.get("refs") else "")
                     + '</article>' for x in b["qa"])
        out.append('<section class="rv masked"><h2>💬 대본 문답 — 답을 떠올린 뒤 눌러서 확인</h2>'
                   '<div class="tools"><button data-mask>답 모두 보기</button></div>' + qa + '</section>')
    return "".join(out)


def _memory_panel(bible: dict | None, lamp: list[dict], url: str = "") -> str:
    """암송 탭: 사무엘학교 + 등불노트(전도·생활·교회)를 하위 탭으로 나눈다."""
    parts = []
    if bible:
        parts.append(("samuel", "사무엘", _bible_panel(bible, url, show_link=False)))
    for t in lamp:
        parts.append((t["key"], t["name"].replace(" 암송", ""), _lamp_section(t)))
    if not parts:
        return ""
    if len(parts) == 1:
        return _bible_panel(bible, url) if bible else parts[0][2]
    chips = "".join(f'<button data-sub="{k}"{" class=on" if i == 0 else ""}>{escape(n)}</button>'
                    for i, (k, n, _) in enumerate(parts))
    panes = "".join(f'<div class="subpane" data-pane="{k}"{"" if i == 0 else " hidden"}>{html}</div>'
                    for i, (k, _, html) in enumerate(parts))
    link = (f'<div class="links" style="margin:0 0 10px"><a href="{escape(url)}">'
            '📖 전체 보기 · 🎯 암송 테스트 →</a></div>') if url else ""
    return f'<div class="subtabs">{chips}</div>{link}{panes}'


def _talk_panel(t: dict, url: str = "") -> str:
    """영어 회화: 오늘의 패턴 + 말하기 연습 + 상황 대화 + 덩어리 표현 + 팁."""
    pct = round(100 * (t["day"] - 1) / t["total_days"])
    rnd = f" · {t['round']}회독" if t["round"] > 1 else ""
    p = t["pattern"]
    out = [f'<div class="prog"><b>Day {t["day"]} / {t["total_days"]} · {escape(t["theme"])}</b>'
           f'<div class="meta">{escape(t["track"])} 회화{rnd}</div>'
           f'<div class="bar"><i style="width:{pct}%"></i></div></div>']
    if url:
        out.append(f'<div class="links" style="margin:0 0 14px"><a href="{escape(url)}">'
                   '💬 지난 패턴 복습 · 🎤 말하기 연습 →</a></div>')

    ex = "".join(f'<li><span class="en">{escape(e["en"])}</span>'
                 f'<button class="say" data-say="{escape(e["en"])}" aria-label="듣기">🔊</button>'
                 f'<span class="ko">{escape(e["ko"])}</span></li>' for e in t["examples"])
    out.append(f'<section class="nw"><h2>🧱 오늘의 패턴</h2>'
               f'<article class="card pat"><div class="form">{escape(p["form"])}</div>'
               f'<div class="pko">{escape(p["ko"])}</div><p class="note">{escape(p["note"])}</p>'
               f'<ul class="ex">{ex}</ul></article></section>')

    drills = "".join(f'<article class="card w"><div class="mean">{escape(d["ko"])}</div>'
                     f'<div class="col"><span class="en">{escape(d["en"])}</span>'
                     f'<button class="say" data-say="{escape(d["en"])}" aria-label="듣기">🔊</button></div></article>'
                     for d in t["drills"])
    out.append('<section class="rv masked"><h2>🔁 말해보기 — 영어로 말한 뒤 눌러서 확인</h2>'
               '<div class="tools"><button data-mask>답 모두 보기</button></div>' + drills + '</section>')

    lines = "".join(f'<p><b>{"A" if l["who"] == "A" else "B"}</b> '
                    f'<span class="en">{escape(l["en"])}</span>'
                    f'<button class="say" data-say="{escape(l["en"])}" aria-label="듣기">🔊</button>'
                    f'<span class="ko">{escape(l["ko"])}</span></p>' for l in t["dialog"])
    out.append(f'<section class="nw"><h2>💬 상황 대화 · {escape(t["theme"])}</h2>'
               f'<div class="card dlg">{lines}</div></section>')

    ch = "".join(f'<article class="card w"><div class="top"><span class="en">{escape(c["en"])}</span>'
                 f'<button class="say" data-say="{escape(c["en"])}" aria-label="듣기">🔊</button></div>'
                 f'<div class="mean">{escape(c["ko"])}</div></article>' for c in t["chunks"])
    out.append(f'<section class="nw"><h2>🧩 덩어리 표현 {len(t["chunks"])}개</h2>{ch}</section>')

    tip = t["tip"]
    out.append(f'<section class="nw"><h2>⚠️ {escape(tip["title"])}</h2>'
               f'<article class="card tip">{escape(tip["body"])}</article></section>')
    return "".join(out)


def report_html(cfg: dict, now: datetime, stories: dict[str, list[Story]], terms: list[dict], stats: dict,
                vocab: dict | None = None, archive_url: str = "archive.html", vocab_url: str = "",
                bible: dict | None = None, talk: dict | None = None,
                bible_url: str = "", talk_url: str = "", lamp: list[dict] | None = None) -> str:
    """archive_url: 여러 사용자 모드에서는 /r/<slug>/archive 처럼 개인 주소를 넘긴다."""
    cats = [c for c in cfg["categories"] if stories.get(c["id"])]
    total = sum(len(stories[c["id"]]) for c in cats)
    minutes = max(2, round((total * 45 + len(terms) * 20) / 60))
    title = f"{cfg['report']['title']} · {now:%Y-%m-%d}"

    out = [HEAD.format(title=escape(title), css=CSS)]
    out.append(f'<header><div class="date">{date_label(now)}</div><h1>{escape(cfg["report"]["title"])}</h1>'
               f'<div class="meta">이슈 {total}개 · 용어 {len(terms)}개 · 약 {minutes}분</div></header>')

    tabs = ['<button data-tab="news">📰 뉴스</button>']
    if vocab:
        tabs.append(f'<button data-tab="toeic">📝 토익 Day {vocab["day"]}</button>')
    lamp = lamp or []
    if bible or lamp:
        day_label = bible["day"] if bible else lamp[0]["day"]
        tabs.append(f'<button data-tab="bible">📖 암송 Day {day_label}</button>')
    if talk:
        tabs.append(f'<button data-tab="talk">💬 회화 Day {talk["day"]}</button>')
    if len(tabs) > 1:
        out.append(f'<div class="tabs" role="tablist">{"".join(tabs)}</div>'
                   '<p class="hint">← 좌우로 밀어서 넘기기 →</p>')
    out.append('<div id="p-news">')
    chips = "".join(f'<a href="#{c["id"]}">{c["emoji"]} {escape(c["name"])}</a>' for c in cats)
    out.append(f'<nav>{chips}<a href="#terms">📘 용어</a></nav>')

    brief = "".join(f'<li><a href="#{c["id"]}">{c["emoji"]} {escape(s.headline)}</a></li>'
                    for c in cats for s in stories[c["id"]][:1])
    out.append(f'<div class="brief"><h2>30초 브리핑</h2><ol>{brief}</ol></div>')

    for c in cats:
        cards = "".join(_story_card(s) for s in stories[c["id"]])
        out.append(f'<section id="{c["id"]}"><h2>{c["emoji"]} {escape(c["name"])}</h2>{cards}</section>')

    out.append(f'<section id="terms"><h2>📘 오늘의 용어</h2>{"".join(_term_card(t) for t in terms)}</section>')

    rows = "".join(f"<tr><td>{escape(r['name'])}</td><td>{r['count']}</td><td>{escape(r['error'])}</td></tr>"
                   for r in stats["sources"] if r["error"] or r["count"] == 0)
    errors = "".join(f"<li>{escape(e)}</li>" for e in stats["errors"])
    out.append(
        f'<details><summary>수집 통계</summary>'
        f'<p>기사 {stats["articles"]}건 수집 → 이슈 {stats["clusters"]}개로 묶음 → 후보 {stats["shortlisted"]}개 '
        f'(본문 확보 {stats["enriched"]}개) → 최종 {total}개 선정</p>'
        f'{"<ul>" + errors + "</ul>" if errors else ""}'
        f'{"<p>결과가 없거나 실패한 소스</p><table>" + rows + "</table>" if rows else ""}'
        f'<p>생성 {now:%Y-%m-%d %H:%M} KST</p></details></div>')
    if vocab:
        out.append(f'<div id="p-toeic" hidden>{_toeic_panel(vocab, vocab_url)}</div>')
    if bible or lamp:
        out.append(f'<div id="p-bible" hidden>{_memory_panel(bible, lamp, bible_url)}</div>')
    if talk:
        out.append(f'<div id="p-talk" hidden>{_talk_panel(talk, talk_url)}</div>')
    out.append(f'<div class="links"><a href="{escape(archive_url)}">지난 리포트 보기</a></div></div>'
               + (SCRIPT if (vocab or bible or talk) else "") + '</body></html>')
    return "".join(out)


def write_report(date_str: str, html: str, headline: str) -> None:
    """리포트 저장 + 첫 화면(index.html = 최신 리포트) + 지난 리포트 목록(archive.html) 갱신.

    카카오는 링크가 적용되지 않으면 등록한 도메인 첫 화면으로 보내기 때문에,
    첫 화면 자체가 항상 오늘 리포트여야 버튼이 어떤 경우에도 리포트를 연다.
    """
    DOCS.mkdir(exist_ok=True)
    (DOCS / f"{date_str}.html").write_text(html, encoding="utf-8")

    manifest_path = DOCS / "archive.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    manifest = [m for m in manifest if m["date"] != date_str] + [{"date": date_str, "headline": headline}]
    manifest.sort(key=lambda m: m["date"], reverse=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    items = "".join(f'<a href="{m["date"]}.html">{m["date"]}<small>{escape(m["headline"])}</small></a>'
                    for m in manifest)
    archive = (HEAD.format(title="데일리 뉴스 리포트 · 지난 리포트", css=CSS)
               + f'<header><h1>지난 리포트</h1><div class="meta">{len(manifest)}개</div></header>'
               + f'<div class="archive">{items}</div></div></body></html>')
    (DOCS / "archive.html").write_text(archive, encoding="utf-8")
    # 첫 화면 = 최신 리포트 그대로 (리다이렉트 없이 바로 보이게)
    (DOCS / "index.html").write_text(html, encoding="utf-8")
