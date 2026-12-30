import os
import json
import time
import datetime
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from google import genai

# 1. Gemini API & 한국 시간(KST) 설정
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW_KST = datetime.datetime.now(KST)
TODAY_STR = NOW_KST.strftime("%Y-%m-%d")
DISPLAY_TIME = (
    NOW_KST.strftime("%Y년 %m월 %d일 %p %I:%M (KST)")
    .replace("AM", "오전")
    .replace("PM", "오후")
)

DOCS_DIR = Path("docs")
DAILY_DIR = DOCS_DIR / "daily"
DOCS_DIR.mkdir(exist_ok=True)
DAILY_DIR.mkdir(exist_ok=True)

# 2. 영역별 수집 소스 (확장 반영 완료)
TOPICS = {
    "ai-skills": {
        "title": "AI 스킬·대가 통찰",
        "sources": [
            "https://news.google.com/rss/search?q=AI+agents+OR+LLM+skills+GitHub&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=OpenAI+OR+Anthropic+OR+DeepMind+agents+release&hl=en-US&gl=US&ceid=US:en",
            "https://hnrss.org/newest?q=AI+OR+LLM+OR+agent&points=50",
        ],
        "prompt": (
            "아래 최신 자료를 바탕으로 'AI 스킬·대가 통찰' 데일리 리포트를 한국어 마크다운으로 작성해줘.\n"
            "- 주요 AI 리더·연구소의 관점 및 신규 오픈 제품\n"
            "- 개발자들이 주목하는 GitHub 인기 스킬·오픈소스\n"
            "- 단순 홍보성 기사는 제외하고 참고 원문 링크 유지"
        ),
    },
    "economy": {
        "title": "경제·투자·미용의료",
        "sources": [
            "https://news.google.com/rss/search?q=미국+증시+OR+한국+증시+OR+연준+금리+수급&hl=ko&gl=KR&ceid=KR:ko",
            "https://news.google.com/rss/search?q=미용의료+OR+스킨부스터+OR+보톡스+OR+의료기기+수출&hl=ko&gl=KR&ceid=KR:ko",
        ],
        "prompt": (
            "아래 최신 자료를 바탕으로 '경제·투자·미용의료' 데일리 브리핑을 한국어 마크다운으로 작성해줘.\n"
            "- 미국/한국 증시·수급·거시 흐름\n"
            "- 미용의료 플랫폼·제약/기기사 동향\n"
            "- 핵심 인사이트 3줄 요약 및 원문 링크"
        ),
    },
    "project-101": {
        "title": "101 Project",
        "sources": [
            "https://news.google.com/rss/search?q=Micro-SaaS+OR+solopreneur+AI+automation&hl=en-US&gl=US&ceid=US:en",
            "https://news.google.com/rss/search?q=Product+Hunt+OR+Indie+Hackers+AI+SaaS&hl=en-US&gl=US&ceid=US:en",
        ],
        "prompt": (
            "아래 최신 자료를 바탕으로 '101 Project' 데일리 인사이트를 한국어 마크다운으로 작성해줘.\n"
            "- @fireroutine 스레드 자동화/콘텐츠 소재 아이디어\n"
            "- 해외 1인 창업 및 Micro-SaaS 킵 리스트\n"
            "- 참고 원문 링크 유지"
        ),
    },
}


def fetch_rss_items(url: str, max_items: int = 8) -> str:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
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
    """503 등 일시적 서버 오류 시 자동 재시도"""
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
    """최근 7일치 데일리 문서를 읽어 주간 핵심 요약 + 정확한 데일리 링크 생성"""
    files = sorted(topic_daily_dir.glob("*.md"), reverse=True)[:7]
    combined = []
    link_list = []

    for f in files:
        date_str = f.stem
        text = f.read_text(encoding="utf-8")[:1500]
        combined.append(f"### [{date_str}] 자료\n{text}\n")
        link_list.append(f"- [{date_str} 데일리 상세 보기](docs/daily/{slug}/{f.name})")

    weekly_prompt = (
        f"아래는 최근 7일간의 '{title}' 데일리 리포트 모음이야.\n"
        f"중요한 흐름과 핵심 이슈를 최대 5개로 압축해서 주간 써머리를 한국어 마크다운으로 작성해줘.\n"
        f"- 각 항목에 해당 날짜를 괄호로 표시하고 (예: `[2026-12-30](docs/daily/{slug}/2026-12-30.md)`), 클릭해 상세로 이동할 수 있게 링크를 걸어줘.\n"
        f"- 마지막에 '이번 주 핵심 관전 포인트 2~3개' 섹션을 추가해줘.\n\n"
        + "\n---\n".join(combined)
    )

    weekly_text = generate_with_retry(weekly_prompt)
    links_md = "\n".join(link_list)
    return (
        f"# {title} — 주간 핵심 요약\n\n"
        f"> 마지막 업데이트: {DISPLAY_TIME}\n\n"
        f"{weekly_text}\n\n"
        f"---\n"
        f"## 데일리 상세 아카이브 (최근 7일)\n\n"
        f"{links_md}\n"
    )


def main():
    manifest = {
        "updated_at": DISPLAY_TIME,
        "updated_date": TODAY_STR,
        "topics": {},
    }
    llms_lines = [
        "# Knowledge Hub",
        f"> Last updated: {DISPLAY_TIME}",
        "",
        "## Weekly Summaries & Daily Archives",
    ]

    for slug, cfg in TOPICS.items():
        # 1) 데일리 수집 & 저장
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
        daily_md = f"# {cfg['title']} ({TODAY_STR})\n\n> 업데이트: {DISPLAY_TIME}\n\n{daily_text}\n"
        daily_path.write_text(daily_md, encoding="utf-8")

        # 2) 주간 써머리 생성 & 저장 (상위 문서)
        weekly_md = build_weekly_summary(slug, cfg["title"], topic_daily_dir)
        weekly_path = DOCS_DIR / f"{slug}.md"
        weekly_path.write_text(weekly_md, encoding="utf-8")

        daily_dates = sorted([f.stem for f in topic_daily_dir.glob("*.md")], reverse=True)
        manifest["topics"][slug] = {
            "title": cfg["title"],
            "weekly_path": f"docs/{slug}.md",
            "daily_dates": daily_dates,
        }
        llms_lines.append(f"- [{cfg['title']} (주간 요약)](docs/{slug}.md)")
        for d in daily_dates[:7]:
            llms_lines.append(f"  - [{d} 상세](docs/daily/{slug}/{d}.md)")

    Path("manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    Path("llms.txt").write_text("\n".join(llms_lines) + "\n", encoding="utf-8")
    print(f"완료: {DISPLAY_TIME}")


if __name__ == "__main__":
    main()
