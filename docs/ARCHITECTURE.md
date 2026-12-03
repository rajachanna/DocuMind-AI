# Architecture

## Processing flow

1. Browser sends a multipart file to the local FastAPI server.
2. Filename, extension, byte size and Office archive structure are validated.
3. A format-specific parser extracts readable text and source locations.
4. Text is split into overlapping chunks. Each chunk retains its original locator.
5. SHA-256 identifies exact duplicate uploads.
6. SQLite stores extracted text, metadata and indexed chunks.
7. BM25 ranks chunks for search and Q&A.
8. Q&A returns evidence excerpts and source references. If an LLM endpoint is configured, retrieved passages are sent to it with instructions to cite the supplied references.
9. Summary, extraction and comparison endpoints provide deterministic local analysis.

## Components

- documind/parsers.py: PDF, DOCX, XLSX, PPTX, CSV, TXT and Markdown extraction.
- documind/chunking.py: bounded chunk splitting and locator retention.
- documind/database.py: SQLite schema, persistence, deletion and duplicate detection.
- documind/retrieval.py: BM25, extractive summary, keyword ranking and regex field candidates.
- documind/llm.py: optional provider adapter, server-side credentials and document-grounded prompt.
- documind/service.py: upload, search, ask, compare, summarize and extract orchestration.
- documind/api.py: HTTP routes, input validation and security headers.
- web/: responsive dashboard and offline sample preview.

## Retrieval method

BM25 is a transparent lexical retrieval baseline, not a vector embedding model. It works well for exact names, dates, IDs and terms that occur in documents. It can miss semantically related passages that use different wording. Dense embeddings, hybrid search, reranking and evaluation datasets are planned extensions.

## Data model

The documents table stores the original filename, extension, byte count, SHA-256, extracted character count, page/slide count, timestamp and extracted text.

The chunks table stores document ID, chunk order, text, source locator and token count. Deleting a document cascades to its chunks.

## LLM provider contract

The optional adapter expects an OpenAI-compatible POST {LLM_BASE_URL}/chat/completions endpoint. The API key and model name are read from server environment variables only. Retrieved excerpts are included in the prompt, with instructions to answer only from supplied context and cite numbered sources. Provider output still requires human verification.

## Planned next stages

- OCR for scanned PDFs with per-page provenance.
- Dense embeddings and hybrid BM25 + vector retrieval.
- Reranking and retrieval evaluation with curated question/answer sets.
- Background parsing queue for larger libraries.
- Workspace authentication, multi-tenant isolation and role-based permissions.
- Encrypted storage, retention policy, audit trail and backup/restore.
- Table-aware spreadsheet and chart extraction.
