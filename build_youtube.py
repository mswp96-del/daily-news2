#!/usr/bin/env python3
"""
유튜브 영상 분야별 모음 — youtube.html 생성기

상태 파일: youtube_videos.json  (분야별 영상 목록 + 목록에 들어온 날짜)
원본:      노션 '유튜브 영상 분야별 모음' 페이지 (## 분야 제목 + 글머리표 링크)

사용법
  python build_youtube.py merge notion.md   # 노션 페이지 마크다운을 JSON에 반영 (신규=오늘 날짜, 삭제 반영)
  python build_youtube.py render            # JSON → youtube.html 의 자동 갱신 영역만 교체
  python build_youtube.py check             # JSON과 youtube.html 스크립트 문법 점검

분야 안의 "세부 분야"(s)는 노션이 아니라 이 스크립트가 제목 키워드로 붙인다(CATS 의 subs).
자동 분류가 틀린 영상은 youtube_videos.json 의 s 값을 직접 고치면 다음 갱신에도 유지된다.

카드는 유튜브로 바로 연결된다. 영상 주소는 노션 목록이 아니라 각 노션 페이지 본문에 있으므로,
새 영상을 넣을 때는 그 페이지를 읽어 유튜브 영상 id(11자)를 youtube_videos.json 의 y 값으로 적어 준다.
  python build_youtube.py missing           # y 가 비어 있는 영상(노션 페이지 id) 목록
  python build_youtube.py sety <노션id> <유튜브 주소 또는 id>
y 가 없는 영상은 예전처럼 노션 페이지로 연결된다.

노션 목록에 아직 없는데 페이지에는 남겨 둘 영상은 youtube_videos.json 에 "keep": true 를 적는다.
merge 가 지우지 않고 두며, 나중에 노션 목록에 들어오면 표시를 떼고 보통 영상처럼 다룬다.

사용자가 페이지에서 빼 달라고 한 영상은 youtube_videos.json 의 "skip" 목록에 노션 페이지 id(i)와
유튜브 id(y)를 적는다. 노션 목록에 있어도 merge 가 넣지 않는다. 다시 넣으려면 그 줄을 지운다.

merge 입력(notion.md)은 Notion MCP fetch 결과 <content> 중 '## ' 분야 제목부터
마지막 분야의 목록까지를 그대로 저장한 파일이다. 아래 형식을 모두 읽는다.
  - [제목](https://app.notion.com/p/<id>) (13:44)
  - [제목](https://app.notion.com/p/<id>) (쇼츠) · 유튜브: [주소](주소)   ← 유튜브 id 를 y 값으로 쓴다
  - \\[제목\\](<mention-page url="https://app.notion.com/p/<id>"/>) (48:02)
노션 페이지가 아닌 외부 링크(유튜브 URL 등)는 u 필드로 보관한다.
"""
import json, re, sys, os, datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(HERE, "youtube_videos.json")
HTML_PATH = os.path.join(HERE, "youtube.html")
START = "/* ===== 영상 데이터 (자동 갱신 영역 시작) ===== */"
END = "/* ===== 영상 데이터 (자동 갱신 영역 끝) ===== */"

# 대분류(g)·분야 순서·색·세부 분야(subs)는 여기서만 관리한다. 노션 제목의 이모지는 무시하고 이름으로 매칭한다.
# subs = [(세부 분야 이름, [제목 키워드...]), ...] — 위에서부터 처음 맞는 것으로 정하고,
# 키워드가 빈 마지막 항목이 "나머지"를 받는다. 자동 분류가 틀리면 youtube_videos.json 의 s 값을 직접 고치면 유지된다.
GROUPS = ["AI", "영화", "로봇", "과학", "배움·성장", "사회·경제", "기타"]
CATS = [
    {"k": "AI 미래·전망", "g": "AI", "color": "#C25E4A", "subs": [
        ("AI 콘텐츠·창작", ["드라마", "할리우드", "다큐"]),
        ("AGI·초지능", ["AGI", "초지능", "아이큐", "뛰어넘", "지배", "우월"]),
        ("미래 예측 시나리오", ["예측", "년 후", "2027", "2029", "2030", "2031", "5년", "10년 뒤"]),
        ("사회 변화·담론", [])]},
    {"k": "AI 활용·도구", "g": "AI", "color": "#D07A4E", "subs": [
        ("AI 안경", ["안경"]),
        ("AI 원리·기술", ["논문", "어텐션", "작동 원리", "용어", "딥러닝", "컴퓨터비전", "2017년"]),
        ("클로드·챗GPT·제미나이", ["클로드", "챗GPT", "ChatGPT", "제미나이", "GPT"]),
        ("AI 비서·신제품", ["비서", "뮤즈", "초특급", "미친 AI"]),
        ("활용법·사용 습관", [])]},
    {"k": "AI 윤리·안전·정책", "g": "AI", "color": "#A64B3C", "subs": [
        ("수능 AI 부정행위", ["수능", "커닝", "부정행위", "시험왕", "리트", "재수생"]),
        ("AI 비서 부작용", ["비서", "독촉 전화"]),
        ("정책·국제 정세", ["미국", "정부", "국적", "금융권", "윤리 원칙", "해킹"]),
        ("데이터·이용자 피해", ["공짜", "재료", "숨졌다"]),
        ("통제·멸종 위험", [])]},
    {"k": "자동화", "g": "AI", "color": "#6E6A63"},
    {"k": "영화", "g": "영화", "color": "#9A5B8F", "subs": [
        ("AI 단편영화", ["단편", "Short Film", "ORDIN", "AI Took Over", "라파엘"]),
        ("중세기사 시리즈", ["중세에 티타늄", "중세기사"]),
        ("AI 드라마·시리즈", ["티타늄", "장군님", "이지스", "월드싱크", "마수", "은하철도", "천하극장",
                         "타임슬립", "Mother", "Elara"]),
        ("영화 리뷰·추천", ["결말포함", "영화리뷰", "영화추천", "넷플릭스", "매트릭스", "신작", "최신작",
                       "무비트립", "무드킹", "실사화", "광속"]),
        ("기타 영상", [])]},
    {"k": "휴머노이드 로봇", "g": "로봇", "color": "#B08D57", "subs": [
        ("아틀라스·보스턴 다이나믹스", ["아틀라스", "atlas", "Boston"]),
        ("휴머노이드 일반", [])]},
    {"k": "산업·서비스 로봇", "g": "로봇", "color": "#8F7A4A"},
    {"k": "인체·생명과학", "g": "과학", "color": "#3E7C59", "subs": [
        ("인체 구조·기능", ["Kidney", "Heart", "Gallbladder", "동맥", "Respiratory", "Anatomy"]),
        ("유전·생명·의학", [])]},
    {"k": "우주·천문", "g": "과학", "color": "#3B5B8C", "subs": [
        ("망원경·심우주", ["망원경", "화소", "제임스웹"]),
        ("태양계 탐사", ["화성", "명왕성", "Triton", "태양의", "골든레코드", "누리호"]),
        ("우주 교양", [])]},
    {"k": "물리·화학·공학", "g": "과학", "color": "#2F8C7A", "subs": [
        ("화학", ["화학"]),
        ("물리·양자", ["양자", "엔트로피"]),
        ("공학·기술", [])]},
    {"k": "지구·환경", "g": "과학", "color": "#4E8A3F"},
    {"k": "고고학·역사 미스터리", "g": "과학", "color": "#8C6A3E"},
    {"k": "뇌과학·심리", "g": "배움·성장", "color": "#C79A2E", "subs": [
        ("뇌 구조·신기술", ["Nervous", "Brain", "뇌와 컴퓨터", "꿈"]),
        ("AI와 뇌·사고력", ["AI", "스마트폰", "외주화"]),
        ("심리·뇌 건강", [])]},
    {"k": "공부법", "g": "배움·성장", "color": "#5B8C5A"},
    {"k": "말하기·자기계발", "g": "배움·성장", "color": "#B8793A"},
    {"k": "강의·교육", "g": "배움·성장", "color": "#3F6FA8"},
    {"k": "일자리·미래 역량", "g": "사회·경제", "color": "#B34A3F", "subs": [
        ("교육·진학·학벌", ["대학", "학벌", "수능", "서울대", "공부", "아이로 키우", "사립학교", "철학과"]),
        ("일자리 변화·노동", ["일자리", "취직", "취업", "노동", "직업", "출근", "전문직", "소득", "사라집니다", "돈은"]),
        ("살아남는 역량", [])]},
    {"k": "산업·경제", "g": "사회·경제", "color": "#7A5C9E", "subs": [
        ("AI 비서 경쟁", ["비서"]),
        ("반도체·인프라", ["반도체", "데이터센터"]),
        ("AI와 경제 체제", ["사회주의", "성장", "기본소득"]),
        ("기업·시장 이슈", [])]},
    {"k": "제목 미확인", "g": "기타", "color": "#8A8175"},
]


def sub_of(v):
    """제목 키워드로 세부 분야를 정한다. 세부 분야가 없는 분야는 ""."""
    cat = next((c for c in CATS if c["k"] == v["c"]), None)
    if not cat or not cat.get("subs"):
        return ""
    t = v["t"].lower()
    for name, kws in cat["subs"]:
        if not kws or any(k.lower() in t for k in kws):
            return name
    return ""


def valid_sub(v):
    cat = next((c for c in CATS if c["k"] == v["c"]), None)
    names = [n for n, _ in (cat or {}).get("subs", [])]
    return v.get("s") if v.get("s") in names else sub_of(v)

CAT_KEYS = [c["k"] for c in CATS]

KST = ZoneInfo("Asia/Seoul")


def now_kst():
    return datetime.datetime.now(KST)


def load_json():
    if not os.path.exists(JSON_PATH):
        return {"synced_at": "", "videos": []}
    with open(JSON_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_json(data):
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def unescape_md(s):
    return re.sub(r"\\([\[\]|*_`#()~])", r"\1", s).strip()


LINE_RE = re.compile(
    r"^\s*[-*]\s+\\?\[(?P<title>.*?)\\?\]\("
    r"(?:<mention-page url=\"(?P<murl>[^\"]+)\"/>|(?P<url>[^)\s]+))\)"
    r"\s*(?:\((?P<meta>[^)]*)\))?\s*$"
)
# 줄 끝에 붙는 " · 유튜브: 주소" (매일 자동 분류가 덧붙인다)
YT_TAIL_RE = re.compile(r"\s+·\s*유튜브:\s*(?P<yt>(?:\[|<)?https?://\S.*)$")
DUR_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?$")


def parse_notion_md(text):
    """→ [{t, i|u, c, d, note}] 노션 순서대로"""
    out, cat = [], None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            name = re.sub(r"[^\w가-힣·]+", "", line[3:])
            norm = lambda s: re.sub(r"[\s·]", "", s)
            cat = next((k for k in CAT_KEYS if norm(k) == norm(name)), None)
            if cat is None:
                # 노션에 새 분야가 생기면 그대로 받아들인다 (색은 render 때 회색)
                cat = line[3:].strip()
                cat = re.sub(r"^[^\w가-힣]+", "", cat).strip()
            continue
        tail = YT_TAIL_RE.search(line)
        if tail:
            line = line[:tail.start()]
        m = LINE_RE.match(line)
        if not m or cat is None:
            continue
        title = unescape_md(m.group("title"))
        url = m.group("murl") or m.group("url")
        meta = (m.group("meta") or "").strip()
        dur, note = "", ""
        if meta:
            parts = [p.strip() for p in meta.split(",")]
            if DUR_RE.match(parts[0]):
                dur, note = parts[0], ", ".join(parts[1:])
            else:
                note = meta
        item = {"t": title, "c": cat, "d": dur}
        pid = re.search(r"notion\.(?:so|com)/(?:p/)?(?:[^/?#]*-)?([0-9a-f]{32})", url)
        if pid:
            item["i"] = pid.group(1)
        else:
            item["u"] = url
        if note:
            item["n"] = note
        yt = YT_RE.search(tail.group("yt")) if tail else None
        if yt:
            item["y"] = yt.group(1)
        out.append(item)
    return out


def key_of(v):
    return v.get("i") or v.get("u")


def is_skipped(v, skip):
    """사용자가 빼 달라고 한 영상인지 — 노션 페이지 id 나 유튜브 id 가 skip 에 있으면 True"""
    yt = YT_RE.search(v.get("u", ""))
    return bool({v.get("i"), v.get("y"), yt and yt.group(1)} & skip)


def cmd_merge(md_path):
    text = open(md_path, encoding="utf-8").read()
    fresh = parse_notion_md(text)
    if len(fresh) < 10:
        sys.exit(f"[merge] 노션 목록이 {len(fresh)}편뿐입니다. 입력 파일이 잘못된 것 같아 중단합니다.")
    data = load_json()
    skip = {x for e in data.get("skip", []) for x in (e.get("i"), e.get("y")) if x}
    skipped = [v for v in fresh if is_skipped(v, skip)]
    fresh = [v for v in fresh if not is_skipped(v, skip)]
    old = {key_of(v): v for v in data["videos"]}
    today = now_kst().strftime("%Y-%m-%d")
    seen, merged, added, changed = set(), [], [], []
    for v in fresh:
        k = key_of(v)
        if k in seen:          # 노션에 같은 영상이 두 번 있으면 첫 것만
            continue
        seen.add(k)
        prev = old.get(k)
        if prev:
            nv = dict(prev)
            for f in ("t", "c", "d", "n", "u"):
                if v.get(f) != prev.get(f):
                    changed.append((v["t"], f))
                if f in v:
                    nv[f] = v[f]
                elif f in nv and f != "a":
                    del nv[f]
            if v.get("y") and not nv.get("y"):
                nv["y"] = v["y"]
            nv.pop("keep", None)   # 노션 목록에 들어왔으니 표시를 뗀다
            nv["s"] = valid_sub(nv)
            if not nv["s"]:
                del nv["s"]
            merged.append(nv)
        else:
            v["a"] = today
            if v.get("u") and YT_RE.search(v["u"]):
                v["y"] = YT_RE.search(v["u"]).group(1)
            if sub_of(v):
                v["s"] = sub_of(v)
            merged.append(v)
            added.append(v["t"])
    kept = [v for k, v in old.items() if k not in seen and v.get("keep")]
    merged += kept
    removed = [v["t"] for k, v in old.items() if k not in seen and not v.get("keep")]
    data["videos"] = merged
    data["synced_at"] = now_kst().strftime("%Y-%m-%d %H:%M")
    save_json(data)
    print(f"[merge] 총 {len(merged)}편 · 신규 {len(added)} · 제거 {len(removed)} · 수정 {len(changed)}")
    if kept:
        print(f"[merge] 노션 목록에 없지만 남겨 둔 영상 {len(kept)}편")
    if skipped:
        print(f"[merge] 사용자가 빼기로 해서 넣지 않은 영상 {len(skipped)}편")
    for t in added:
        print("  + " + t)
    for t in removed:
        print("  - " + t)
    for t, f in changed:
        print(f"  ~ ({f}) " + t)


def js_str(s):
    return json.dumps(s, ensure_ascii=False)


def cmd_render():
    data = load_json()
    videos = data["videos"]
    cats = list(CATS)
    for v in videos:  # 노션에 새 분야가 있으면 뒤에 추가
        if v["c"] not in [c["k"] for c in cats]:
            cats.append({"k": v["c"], "g": "기타", "color": "#8A8175"})

    lines = [START,
             f'const SYNCED_AT = {js_str(data["synced_at"])};',
             f"const GROUPS = {json.dumps(GROUPS, ensure_ascii=False)};",
             "const CATS = ["]
    lines += [f'  {{k:{js_str(c["k"])}, g:{js_str(c.get("g", "기타"))}, color:{js_str(c["color"])}, '
              f'subs:{json.dumps([n for n, _ in c.get("subs", [])], ensure_ascii=False)}}},' for c in cats]
    lines[-1] = lines[-1].rstrip(",")
    lines.append("];")
    lines.append("// t=제목, i=노션 페이지 id(또는 u=외부 링크), c=분야, s=세부 분야, y=유튜브 영상 id(있으면 카드가 유튜브로 바로 열림), d=길이(모르면 \"\"), n=비고, a=목록에 들어온 날짜")
    lines.append("const VIDEOS = [")
    body = []
    for c in cats:
        items = [v for v in videos if v["c"] == c["k"]]
        if not items:
            continue
        for v in items:
            fields = [f"t:{js_str(v['t'])}"]
            fields.append(f"i:{js_str(v['i'])}" if v.get("i") else f"u:{js_str(v['u'])}")
            fields += [f"c:{js_str(v['c'])}"]
            if valid_sub(v):
                fields.append(f"s:{js_str(valid_sub(v))}")
            if v.get("y"):
                fields.append(f"y:{js_str(v['y'])}")
            fields.append(f"d:{js_str(v.get('d', ''))}")
            if v.get("n"):
                fields.append(f"n:{js_str(v['n'])}")
            fields.append(f"a:{js_str(v.get('a', ''))}")
            body.append("  {" + ", ".join(fields) + "},")
        body.append("")
    while body and body[-1] == "":
        body.pop()
    if body:
        body[-1] = body[-1].rstrip(",")
    lines += body
    lines += ["];", END]
    block = "\n".join(lines)

    html = open(HTML_PATH, encoding="utf-8").read()
    s, e = html.find(START), html.find(END)
    if s < 0 or e < 0:
        sys.exit("[render] youtube.html 에서 자동 갱신 영역 표식을 찾지 못했습니다.")
    new_html = html[:s] + block + html[e + len(END):]
    if new_html == html:
        print("[render] 변경 없음")
        return 2
    open(HTML_PATH, "w", encoding="utf-8").write(new_html)
    print(f"[render] youtube.html 갱신 — 총 {len(videos)}편, 분야 {len([c for c in cats if any(v['c']==c['k'] for v in videos)])}개")
    return 0


def cmd_check():
    data = load_json()
    keys = [key_of(v) for v in data["videos"]]
    dup = {k for k in keys if keys.count(k) > 1}
    assert not dup, f"중복 id: {dup}"
    for v in data["videos"]:
        assert v.get("t") and v.get("c") and (v.get("i") or v.get("u")), v
        assert v.get("a"), f"a 없음: {v['t']}"
    html = open(HTML_PATH, encoding="utf-8").read()
    s, e = html.find(START), html.find(END)
    assert 0 <= s < e, "표식 없음"
    import subprocess, tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(html[s:e + len(END)])
        f.write("\nif(VIDEOS.length<10) throw new Error('too few'); console.log('OK', VIDEOS.length, 'videos');")
        p = f.name
    r = subprocess.run(["node", p], capture_output=True, text=True)
    os.unlink(p)
    if r.returncode != 0:
        sys.exit("[check] JS 오류:\n" + r.stderr)
    print("[check]", r.stdout.strip())


YT_RE = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/|/embed/)([\w-]{11})")


def yt_id(s):
    m = YT_RE.search(s)
    if m:
        return m.group(1)
    return s if re.fullmatch(r"[\w-]{11}", s) else ""


def cmd_missing():
    for v in load_json()["videos"]:
        if v.get("i") and not v.get("y"):
            print(v["i"], v["t"])


def cmd_sety(nid, url):
    y = yt_id(url)
    if not y:
        sys.exit("[sety] 유튜브 영상 id를 찾지 못했습니다: " + url)
    data = load_json()
    hit = [v for v in data["videos"] if v.get("i") == nid.replace("-", "")]
    if not hit:
        sys.exit("[sety] 그런 노션 페이지 id가 없습니다: " + nid)
    hit[0]["y"] = y
    save_json(data)
    print("[sety]", hit[0]["t"], "→", y)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "merge":
        cmd_merge(sys.argv[2])
    elif cmd == "render":
        sys.exit(cmd_render())
    elif cmd == "missing":
        cmd_missing()
    elif cmd == "sety":
        cmd_sety(sys.argv[2], sys.argv[3])
    elif cmd == "check":
        cmd_check()
    else:
        sys.exit(__doc__)
