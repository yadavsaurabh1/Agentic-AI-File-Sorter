
import streamlit as st
from pathlib import Path
import json
import os
import re
import shutil
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types


load_dotenv()


def load_secret(name: str, file_env_name: str | None = None, default_file: str | None = None) -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    file_hint = os.environ.get(file_env_name, "").strip() if file_env_name else ""
    file_path = Path(file_hint or (default_file or "")).expanduser() if (file_hint or default_file) else None
    if file_path and file_path.is_file():
        lines = file_path.read_text(encoding="utf-8").splitlines()
        if lines and lines[0].strip():
            return lines[0].strip()
    raise RuntimeError(f"Missing secret: {name}")


def sanitize_filename(name: str) -> str:
    name = name.strip().replace(" ", "_")
    name = re.sub(r"[^A-Za-z0-9._-]+", "", name)
    return name[:180] if name else "file"


def unique_path(folder: Path, filename: str) -> Path:
    candidate = folder / filename
    if not candidate.exists():
        return candidate
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    n = 1
    while True:
        alt = folder / f"{stem}_{n}{suffix}"
        if not alt.exists():
            return alt
        n += 1


def classify_with_gemini(file_path: Path, client: genai.Client) -> dict:
    prompt = f"""You are a file-sorting assistant.
Return one JSON object only with keys exactly: new_filename, category, notes.
- new_filename: ASCII, descriptive, include extension.
- category: short folder name like documents, images, data, code, others.
- notes: one short sentence.
File path: {file_path}
Original file name: {file_path.name}
"""
    cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.1,
        max_output_tokens=140,
    )
    uploaded = client.files.upload(file=str(file_path))
    try:
        handle = uploaded.name
        for _ in range(60):
            uploaded = client.files.get(name=handle)
            state = getattr(uploaded, "state", None)
            label = getattr(state, "name", str(state)) if state is not None else "ACTIVE"
            if label == "ACTIVE":
                break
            if label == "FAILED":
                raise RuntimeError("Uploaded file failed processing in Gemini")
            time.sleep(2)

        response = client.models.generate_content(
            model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite"),
            contents=[types.Part.from_text(text=prompt), uploaded],
            config=cfg,
        )
        text = (response.text or "").strip()
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("Model did not return valid JSON")
        return json.loads(text[start : end + 1])
    finally:
        try:
            client.files.delete(name=uploaded.name)
        except Exception:
            pass


def process_one_file(file_path: Path, client: genai.Client, dest_root: Path) -> tuple[Path, dict]:
    decision = classify_with_gemini(file_path, client)
    raw_name = str(decision.get("new_filename", file_path.name))
    raw_category = str(decision.get("category", "uncategorized"))
    safe_name = sanitize_filename(raw_name)
    if not Path(safe_name).suffix:
        safe_name = sanitize_filename(file_path.stem + file_path.suffix)
    safe_category = sanitize_filename(raw_category).strip("._-") or "uncategorized"

    target_folder = dest_root / safe_category
    target_folder.mkdir(parents=True, exist_ok=True)
    final_path = unique_path(target_folder, safe_name)
    shutil.move(str(file_path), str(final_path))
    return final_path, decision


st.set_page_config(page_title="Sort Me Agent", page_icon="🗂️")
st.title("🗂️ Sort Me Agent")
st.caption("Select a folder, then choose a file to sort.")

try:
    GEMINI_API_KEY = load_secret("GEMINI_API_KEY", "GEMINI_API_KEY_FILE", "gemini_api_key.txt")
    client = genai.Client(api_key=GEMINI_API_KEY)
except Exception as exc:
    st.error(f"Failed to initialize Gemini client: {exc}")
    st.stop()

DEST_ROOT = Path.home() / "Desktop" / "Sorted"
DEST_ROOT.mkdir(parents=True, exist_ok=True)

base_options = {
    "Desktop": Path.home() / "Desktop",
    "Documents": Path.home() / "Documents",
    "Downloads": Path.home() / "Downloads",
}

base_name = st.selectbox("Base location", list(base_options.keys()))
base_dir = base_options[base_name]

if not base_dir.exists():
    st.error(f"Base folder not found: {base_dir}")
    st.stop()

folders = [base_dir] + sorted([p for p in base_dir.iterdir() if p.is_dir()], key=lambda p: p.name.lower())
selected_folder = Path(st.selectbox("Folder", [str(p) for p in folders]))

files = sorted([p for p in selected_folder.iterdir() if p.is_file() and not p.name.startswith(".")], key=lambda p: p.name.lower())
if not files:
    st.warning("No files found in selected folder.")
    st.stop()

selected_file = st.selectbox("File", [str(p) for p in files])

if st.button("Sort file"):
    selected_path = Path(selected_file)
    if not selected_path.exists() or not selected_path.is_file():
        st.error("Selected file no longer exists.")
    else:
        with st.spinner("Sorting file..."):
            try:
                moved_path, decision = process_one_file(selected_path, client, DEST_ROOT)
                st.success(f"Sorted successfully: {moved_path}")
                st.write(f"Notes: {decision.get('notes', '')}")
                st.write(f"Category: {decision.get('category', 'uncategorized')}")
                st.write(f"New filename: {decision.get('new_filename', moved_path.name)}")
            except Exception as exc:
                st.error(f"Sorting failed: {exc}")
