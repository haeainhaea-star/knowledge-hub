import os
import json
import time
import datetime
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from google import genai

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW_KST = datetime.datetime.now(KST)
TODAY_STR = NOW_KST.strftime("%Y-%m-%d")
WEEK_START_STR = (NOW_KST - datetime.timedelta(days=6)).strftime("%Y-%m-%d")
WEEK_RANGE_LABEL = f"{WEEK_START_STR} ~ {TODAY_STR}"
DISPLAY_TIME = (
    NOW_KST.strftime("%Y년 %m월 %d일 %p %I:%M (KST)")
    .replace("AM", "오전")
    .replace("PM", "오후")
)

DOCS_DIR = Path("docs")
DAILY_DIR = DOCS_DIR / "daily"
DOCS_DIR.mkdir(exist_ok=True)
DAILY_DIR.mkdir(exist_ok=True)

TOPICS = {
    "ai-skills": {
        "title": "AI 스킬 · 오픈소스",
        "sources": [
            "https://news.google.com/rss/search?q=AI+agents+OR+LLM+skills+GitHub+open+source&hl=en-US&gl=US&ceid=US:en",
            "https://hnrss.org/newest?q=AI+OR+LLM+OR+agent&points=50",
        ],
        "prompt": (
            "아래 자료를 바탕으로 'AI 스킬 · 오픈소스' 데일리 노트를 한국어 마크다운으로 작성해줘.\n"
            "- 실무에 바로 써볼 수 있는 신규 오픈소스, 에이전트 스킬, 프롬프트/워크플로우 도구 중심\n"
            "- 각 항목은 [무엇인가] / [왜 주목할 만한가] / [원문 링크] 3줄 구조로 간결하게 정리\n"
            "- 이모지, 과장된 수식어, 홍보성 기사는 제외"
        ),
    },
    "ai-leaders": {
        "title": "AI 시장 뉴스",
        "sources": [
            # 글로벌 AI 빅뉴스, 논란, 해킹/보안 사고, 리더 발언 포괄 수집
            "https://news.google.com/rss/search?q=AI+(Meta+OR+OpenAI+OR+Anthropic+OR+Google+OR+Gemini+OR+xAI)&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=AI+(hack+OR+breach+OR+security+OR+controversy+OR+CEO+OR+regulation)&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=AI+해킹+OR+보안+OR+논란+OR+오픈AI+OR+제미나이+OR+메타&hl=ko&gl=KR&ceid=KR:ko",
        ],
        "prompt": (
            "아래 자료를 바탕으로 'AI 시장 뉴스' 데일리 노트를 한국어 마크다운으로 작성해줘.\n"
            "- 빅테크 주요 발표, 리더 발언·논란, 해킹·보안 사고, 규제·시장 판도 변화 중 파급력이 큰 이슈 우선 선별\n"
            "- 각 항목은 [핵심 사실] / [왜 중요한가] / [원문 링크] 3줄 구조로 간결하게 정리\n"
            "- 이모지, 과장된 수식어, 단순 홍보 단신은 제외"
        ),
    },
    "economy": {
        "title": "경제 · 투자 · 미용의료",
        "sources": [
            "https://news.google.com/rss/search?q=미국+증시+OR+한국+증시+OR+연준+금리+수급&hl=ko&gl=KR&ceid=KR:ko",
            "https://news.google.com/rss/search?q=미용의료+OR+스킨부스터+OR+보톡스+OR+의료기기+수출&hl=ko&gl=KR&ceid=KR:ko",
        ],
        "prompt": (
            "아래 자료를 바탕으로 '경제 · 투자 · 미용의료' 데일리 브리핑을 한국어 마크다운으로 작성해줘.\n"
            "- '거시·증시'와 '미용의료·기기사' 두 소제목으로 구분\n"
            "- 각 항목은 사실과 원문 링크 중심으로 담백하게 정리 (이모지 금지)"
        ),
    },
    "project-101": {
        "title": "101 Project",
        "sources": [
            "https://news.google.com/rss/search?q=Micro-SaaS+OR+solopreneur+AI+automation&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=Product+Hunt+OR+Indie+Hackers+AI+SaaS&hl=en-US&gl=US&ceid=US:en",
        ],
        "prompt": (
            "아래 자료를 바탕으로 '101 Project' 데일리 인사이트를 한국어 마크다운으로 작성해줘.\n"
            "- 해외 1인 창업, Micro-SaaS, AI 자동화 수익화 사례 중심\n"
            "- @fireroutine 콘텐츠 소재로 쓸 만한 관점 1~2줄 포함 (이모지 금지, 원문 링크 유지)"
        ),
    },
}


def fetch_rss_items(url: str, max_items: int = 8) -> str:
    try:
        parts = urllib.parse.urlsplit(url)
        encoded_query = urllib.parse.quote(parts.query, safe="=&+")
        safe_url = urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, parts.path, encoded_query, parts.fragment)
        )
        req = urllib.request.Request(safe_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall(".//item")[:max_items]:
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            items.append(f"- [{title}]({link})")
        return "\n".join(items)
    except Exception as e:
        return f"- 수집 오류 ({url}): {e}"


def generate_with_retry(prompt: str, retries: int = 3, delay: int = 10) -> str:
    for attempt in range(1, retries + 1):
        try:
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
            )
            return resp.text
        except Exception as e:
            if attempt == retries:
                raise
            print(f"일시적 오류 ({attempt}/{retries}): {e} — {delay * attempt}초 후 재시도")
            time.sleep(delay * attempt)


def build_weekly_summary(slug: str, title: str, topic_daily_dir: Path) -> str:
    files = sorted(topic_daily_dir.glob("*.md"), reverse=True)[:7]
    combined = []

    for f in files:
        date_str = f.stem
        text = f.read_text(encoding="utf-8")[:1500]
        combined.append(f"### [{date_str}]\n{text}\n")

    weekly_prompt = (
        f"아래는 최근 7일({WEEK_RANGE_LABEL}) 간의 '{title}' 데일리 노트 모음이야.\n"
        f"모바일 카드에서 10초 안에 훑어볼 수 있도록 가장 중요한 핵심 3~4개만 엄선해 한국어 마크다운으로 작성해줘.\n\n"
        f"[작성 규칙 - 반드시 준수]\n"
        f"1. 각 항목은 정확히 아래 형태를 따를 것:\n"
        f"   - **짧은 핵심 제목 (15자 내외)**: 핵심 내용 1줄 요약 (YYYY-MM-DD)\n"
        f"2. 인사말, 배경 설명, 이모지, AI스러운 수식어는 절대 넣지 말 것.\n"
        f"3. 마지막 줄은 인용구(`>`)를 사용해 `> 관전 포인트: ...` 한 줄로만 마무리할 것.\n\n"
        + "\n---\n".join(combined)
    )

    weekly_text = generate_with_retry(weekly_prompt)
    return f"{weekly_text}\n"


def main():
    manifest = {
        "updated_at": DISPLAY_TIME,
        "updated_date": TODAY_STR,
        "week_range": WEEK_RANGE_LABEL,
        "topics": {},
    }
    llms_lines = [
        "# Knowledge Hub",
        f"> Last updated: {DISPLAY_TIME} | Range: {WEEK_RANGE_LABEL}",
        "",
    ]

    for slug, cfg in TOPICS.items():
        topic_daily_dir = DAILY_DIR / slug
        topic_daily_dir.mkdir(parents=True, exist_ok=True)

        raw_texts = [fetch_rss_items(url) for url in cfg["sources"]]
        full_prompt = (
            f"{cfg['prompt']}\n\n---\n"
            f"[수집 시각: {DISPLAY_TIME}]\n"
            f"[수집된 원문]\n" + "\n".join(raw_texts)
        )
        daily_text = generate_with_retry(full_prompt)
        daily_path = topic_daily_dir / f"{TODAY_STR}.md"
        daily_md = f"# {cfg['title']} ({TODAY_STR})\n\n{daily_text}\n"
        daily_path.write_text(daily_md, encoding="utf-8")

        weekly_md = build_weekly_summary(slug, cfg["title"], topic_daily_dir)
        (DOCS_DIR / f"{slug}.md").write_text(weekly_md, encoding="utf-8")

        daily_dates = sorted([f.stem for f in topic_daily_dir.glob("*.md")], reverse=True)
        manifest["topics"][slug] = {
            "title": cfg["title"],
            "weekly_path": f"docs/{slug}.md",
            "daily_dates": daily_dates,
        }
        llms_lines.append(f"- [{cfg['title']}](docs/{slug}.md)")

    Path("manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    Path("llms.txt").write_text("\n".join(llms_lines) + "\n", encoding="utf-8")
    print(f"완료: {DISPLAY_TIME}")


if __name__ == "__main__":
    main()
