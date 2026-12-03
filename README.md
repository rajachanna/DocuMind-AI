# DocuMind AI

**Turn business documents into a searchable, source-cited knowledge workspace.**

[Open the repository](https://github.com/rajachanna/DocuMind-AI) · [NextGen Tech Solutions](https://nextgentechdev.com)

[**Live sample preview**](https://rajachanna.github.io/DocuMind-AI/) — fictional documents and browser-only preview; run the Python server for real uploads and indexing.

![DocuMind AI dashboard](docs/dashboard-desktop.png)

> **Honest capability note:** DocuMind v0.1.0 extracts and indexes text from PDFs, Word, Excel, PowerPoint, CSV, TXT and Markdown. It uses BM25 lexical retrieval and source-located excerpts by default. Generated LLM answers are optional and require a configured compatible provider. The built-in summary and field extraction are extractive/pattern-based, not generative AI. Scanned-PDF OCR and dense vector embeddings are not implemented in this version.

## What it does

- Upload and extract common business document formats.
- Chunk extracted text while retaining page, slide, paragraph, sheet-row or CSV-row locations.
- Search across a document library with BM25 ranking.
- Ask questions and retrieve supporting passages with file/location citations.
- Optionally generate document-grounded answers using an OpenAI-compatible chat-completions endpoint.
- Create lightweight extractive summaries.
- Extract candidate emails, dates, amounts, reference IDs, phone-like strings and URLs.
- Compare 2–6 documents using shared/unique keywords and summaries.
- Maintain a local SQLite knowledge library with duplicate-file detection and document deletion.
- Responsive SaaS-style dashboard and fictional sample workspace for a static GitHub Pages preview.

## Screenshots

| Desktop workspace | Mobile workspace |
|---|---|
| ![Desktop](docs/dashboard-desktop.png) | ![Mobile](docs/dashboard-mobile.png) |

## Quick start

Python 3.10+ is required.

    git clone https://github.com/rajachanna/DocuMind-AI.git
    cd DocuMind-AI
    python -m venv .venv

Windows PowerShell:

    .venv\Scripts\Activate.ps1

macOS / Linux:

    source .venv/bin/activate

Install and start:

    pip install -r requirements.txt
    cp .env.example .env
    python server.py

Open http://127.0.0.1:8000.

On Windows PowerShell, copy the sample environment file with:

    Copy-Item .env.example .env

Uploaded files are parsed in memory; extracted text and chunks are stored in data/documind.sqlite3. Original uploaded binary files are not retained by default.

## Optional LLM configuration

Without an LLM provider, DocuMind still searches documents and returns matching evidence passages. It explicitly labels these as retrieval-only rather than pretending they are generated answers.

To enable generated RAG answers, edit .env on the server:

    LLM_BASE_URL=https://your-provider.example/v1
    LLM_API_KEY=your-private-key
    LLM_MODEL=your-chat-model

The provider must expose an OpenAI-compatible POST /chat/completions endpoint. Keep the key on the server; it is never embedded in browser JavaScript or returned by the health endpoint. Retrieved excerpts and the user's question are sent to that provider when generation is enabled. Use only a provider and documents approved for your data classification.

## Supported file formats

| Format | Extraction | Source locator |
|---|---|---|
| PDF | Text layer via pypdf | Page |
| DOCX | Paragraphs and tables | Paragraph / table row |
| XLSX | Cell values, read-only | Sheet / row |
| PPTX | Text boxes and tables | Slide |
| CSV | Rows | CSV row |
| TXT / MD | UTF-8 text | Text |

Scanned image-only PDFs return a clear OCR-required message. OCR is a planned extension. Embedded images, charts and handwritten text are not visually interpreted in v0.1.0.

## Main API routes

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | Server status and configured features |
| GET | /api/documents | List indexed documents |
| POST | /api/upload | Extract, chunk and index one file |
| GET | /api/documents/{id} | Metadata and extracted text preview |
| DELETE | /api/documents/{id} | Delete document and its chunks |
| POST | /api/search | BM25 search with source locators |
| POST | /api/ask | Retrieval-grounded Q&A / optional LLM RAG |
| POST | /api/summarize | Extractive summary |
| POST | /api/extract | Pattern-based field candidates |
| POST | /api/compare | Compare 2–6 documents |

Interactive API docs are intentionally disabled by default. Request and response examples are in docs/API.md.

## Architecture

    Browser dashboard
          |
          v
    FastAPI application
       |       |
       |       +--> Optional LLM provider (server-side key only)
       |
       +--> File validation and format parsers
       |
       +--> Text chunking with source locators
       |
       +--> BM25 retrieval / extractive utilities
       |
       +--> SQLite document + chunk store

See Architecture, Security and Deployment documentation in the docs folder.

## Tests

    python -m unittest discover -s tests -v
    python -m compileall -q documind server.py
    node --check web/app.js

The test suite covers parser validation, DOCX/XLSX/PPTX extraction, chunking, BM25 ranking, duplicate uploads, retrieval citations, summaries, structured field extraction, document comparison and database deletion.

## Static portfolio preview

The GitHub Pages preview uses two clearly fictional sample documents and browser-only preview logic. It is not connected to your local database or an LLM provider. To upload files and use the actual backend, run the local application using the steps above.

## Security and limitations

- Default server binding is 127.0.0.1; keep it private.
- Do not expose this development app to the public internet without authentication, TLS, rate limits, tenant isolation, monitoring, backups and a hardened deployment.
- 20 MB per file, 100 documents per local library and bounded text/archive extraction.
- Original uploaded binaries are not saved; extracted text is stored locally until the document is deleted.
- Optional LLM generation sends retrieved text excerpts and the question to the configured provider.
- The app is a portfolio MVP, not a certified legal, medical, financial or compliance system.

## License

MIT — see LICENSE.

**Built by NextGen Tech Solutions.**

---

### Contact & Collaboration

**Telegram:** [@Mukhtiarali_99](https://t.me/Mukhtiarali_99)
