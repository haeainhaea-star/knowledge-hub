import os
import json
import pathlib
import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build

ROOT_FOLDER_ID = "1Ch-1mP4Tra9l7fW9DyeB91BHOw-DIWJB"
TARGET_AREAS = ["ai-skills", "economy", "project-101"]
DOCS_DIR = pathlib.Path("docs")


def get_drive_service():
    raw_key = os.environ["GCP_SA_KEY"]
    info = json.loads(raw_key)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", credentials=creds)


def find_subfolders(service, parent_id):
    query = (
        f"'{parent_id}' in parents and "
        "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    res = service.files().list(
        q=query,
        fields="files(id, name)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()
    return {f["name"]: f["id"] for f in res.get("files", [])}


def fetch_folder_docs(service, folder_id):
    query = f"'{folder_id}' in parents and trashed = false"
    res = service.files().list(
        q=query,
        orderBy="modifiedTime desc",
        fields="files(id, name, mimeType, modifiedTime)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()

    items = []
    for f in res.get("files", []):
        mime = f["mimeType"]
        if mime == "application/vnd.google-apps.document":
            content = (
                service.files()
                .export(fileId=f["id"], mimeType="text/markdown")
                .execute()
                .decode("utf-8")
            )
        elif mime in ("text/markdown", "text/plain"):
            content = (
                service.files()
                .get_media(fileId=f["id"])
                .execute()
                .decode("utf-8")
            )
        else:
            continue

        items.append({
            "title": f["name"],
            "updated_at": f["modifiedTime"],
            "content": content.strip(),
        })
    return items


def main():
    DOCS_DIR.mkdir(exist_ok=True)
    service = get_drive_service()
    subfolders = find_subfolders(service, ROOT_FOLDER_ID)

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    manifest = {"updated_at": now_iso, "areas": {}}
    llms_bundle = [f"# Knowledge Hub Master Context\nLast synced: {now_iso}\n"]

    for area in TARGET_AREAS:
        folder_id = subfolders.get(area)
        docs = fetch_folder_docs(service, folder_id) if folder_id else []

        md_parts = [f"# {area.upper()} Knowledge Base\n_Last synced: {now_iso}_\n"]
        for d in docs:
            md_parts.append(
                f"## {d['title']}\n_Updated: {d['updated_at']}_\n\n{d['content']}"
            )

        area_md = "\n\n---\n\n".join(md_parts)
        (DOCS_DIR / f"{area}.md").write_text(area_md, encoding="utf-8")
        llms_bundle.append(area_md)

        manifest["areas"][area] = {
            "doc_count": len(docs),
            "markdown_file": f"./{area}.md",
            "documents": docs,
        }

    (DOCS_DIR / "llms.txt").write_text(
        "\n\n====================\n\n".join(llms_bundle), encoding="utf-8"
    )
    (DOCS_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
