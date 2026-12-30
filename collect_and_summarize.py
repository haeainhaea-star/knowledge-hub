import os
import json
import datetime
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from google import genai

# 1. Gemini API 클라이언트 초기화
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

DOCS_DIR = Path("docs")
DOCS_DIR.mkdir(exist_ok=True)
TODAY = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

# 2. 영역별 수집 소스 (필요에 따라 RSS/API 주소 자유롭게 추가·변경)
TOPICS = {
    "ai-skills": {
        "title": "AI 스킬·대가 통찰",
        "sources": [
            "https://news.google.com/rss/search?q=AI+agents+OR+LLM+skills+GitHub&hl=en-US&gl=US&ceid=US:en",
        ],
        "prompt": (
            "아래 최신 자료를 바탕으로 'AI 스킬·대가 통찰' 리포트를 한국어 마크다운으로 작성해줘.\n"
            "- 주요 AI 리더들의 세계관·관점\n"
            "- 신규 오픈 제품 및 GitHub 인기 스킬\n"
            "- 주말 우선순위(P1~P3) 정리"
        ),
    },
    "economy": {
        "title": "경제·투자·미용의료",
        "sources": [
            "https://news.google.com/rss/search?q=미국+증시+OR+미용의료+OR+제약+기기사&hl=ko&gl=KR&ceid=KR:ko",
        ],
        "prompt": (
            "아래 최신 자료를 바탕으로 '경제·투자·미용의료' 브리핑을 한국어 마크다운으로 작성해줘.\n"
            "- 미국/한국 증시·수급·거시 흐름\n"
            "- 미용의료 플랫폼·권역·제약/기기사 동향\n"
            "- 핵심 인사이트 3줄 요약"
        ),
    },
    "project-101": {
        "title": "101 Project",
        "sources": [
            "https://news.google.com/rss/search?q=Micro-SaaS+OR+solopreneur+AI+automation&hl=en-US&gl=US&ceid=US:en",
        ],
        "prompt": (
            "아래 최신 자료를 바탕으로 '101 Project' 인사이트를 한국어 마크다운으로 작성해줘.\n"
            "- @fireroutine 스레드 자동화/콘텐츠 아이디어\n"
            "- 해외 1인 창업 및 Micro-SaaS 킵 리스트\n"
            "- 바로 적용해볼 실행 액션 1~2개"
        ),
    },
}


def fetch_rss_items(url: str, max_items: int = 8) -> str:
    """RSS 피드에서 제목과 링크를 추출"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall(".//item")[:max_items]:
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            pub_date = item.findtext("pubDate", "")
            items.append(f"- [{title}]({link}) ({pub_date})")
        return "\n".join(items)
    except Exception as e:
        return f"- 수집 오류 ({url}): {e}"


def main():
    manifest = {"updated_at": TODAY, "docs": []}
    llms_lines = [
        "# Knowledge Hub",
        f"> Last updated: {TODAY}",
        "",
        "## Documents",
    ]

    for slug, cfg in TOPICS.items():
        raw_texts = [fetch_rss_items(url) for url in cfg["sources"]]
        combined_raw = "\n".join(raw_texts)

        full_prompt = (
            f"{cfg['prompt']}\n\n"
            f"---\n"
            f"[수집 시각: {TODAY}]\n"
            f"[수집된 원문 목록]\n{combined_raw}"
        )

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=full_prompt,
        )

        md_path = DOCS_DIR / f"{slug}.md"
        content = f"# {cfg['title']}\n\n> 업데이트: {TODAY}\n\n{response.text}\n"
        md_path.write_text(content, encoding="utf-8")

        manifest["docs"].append({"slug": slug, "title": cfg["title"], "path": f"docs/{slug}.md"})
        llms_lines.append(f"- [{cfg['title']}](docs/{slug}.md)")

    # manifest.json & llms.txt 갱신
    Path("manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    Path("llms.txt").write_text("\n".join(llms_lines) + "\n", encoding="utf-8")
    print("수집 및 요약 완료!")


if __name__ == "__main__":
    main()
