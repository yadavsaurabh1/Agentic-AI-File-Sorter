# Sort Me Agent

An intelligent file-sorting agent that renames and categorizes files into structured folders.

## Project Files

- `Sort_Me_Agent.ipynb` — development notebook (RAG + graph + evaluation + app generator)
- `sort_me_streamlit.py` — standalone Streamlit app for end-user sorting

## Features

- Folder + file selector UI in Streamlit
- Gemini-powered classification with actual file upload/content awareness
- Safe filename sanitization
- Category-based organization into `~/Desktop/Sorted/<category>/`
- Duplicate-safe renaming (`_1`, `_2`, etc.)
- ChromaDB-backed policy knowledge base in notebook workflow
- LangGraph pipeline with memory, routing, tool use, and eval gate (notebook)

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install google-genai langgraph langchain-core chromadb sentence-transformers streamlit python-dotenv
```

3. Create `.env` in project root:

```env
GEMINI_API_KEY=your_gemini_api_key
HF_TOKEN=your_huggingface_token
```

Optional fallback:
- `gemini_api_key.txt` (first line = Gemini key)

## Run the App

```bash
streamlit run sort_me_streamlit.py
```

Then in the UI:
1. Select base location
2. Select folder
3. Select file
4. Click **Sort file**

Sorted output is moved to:
- `~/Desktop/Sorted/<category>/...`

## Notebook Usage

Use `Sort_Me_Agent.ipynb` for:
- architecture and design walkthrough
- testing/evaluation prompts
- generator logic for Streamlit app

The notebook generator is configured to avoid overwriting an existing `sort_me_streamlit.py`.

## Security Notes

Do not commit secrets. Ensure `.gitignore` includes:

```gitignore
.env
gemini_api_key.txt
hf_token.txt
__pycache__/
.ipynb_checkpoints/
```

