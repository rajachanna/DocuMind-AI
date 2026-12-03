# API reference

Base URL: http://127.0.0.1:8000

## Health

    GET /api/health

Returns service name, version, supported formats, upload limits and whether an LLM provider is configured. It never returns the provider API key.

## Upload

    POST /api/upload
    Content-Type: multipart/form-data
    field: file

Returns document metadata and the indexed chunk count. Exact duplicate files return HTTP 409. Invalid/unsupported files return HTTP 422. Oversized files return HTTP 413.

## List and inspect

    GET /api/documents
    GET /api/documents/{document_id}

The list contains metadata only. Detail returns up to 16,000 characters of extracted-text preview.

## Delete

    DELETE /api/documents/{document_id}

Deletes the document record and all associated chunks. Returns HTTP 404 when not found.

## Search

    POST /api/search
    {
      "query": "supplier dispatch deadline",
      "document_ids": null,
      "top_k": 6
    }

Returns BM25-ranked snippets, file names, source locators and relevance scores.

## Ask

    POST /api/ask
    {
      "question": "What is the proposed launch budget?",
      "document_ids": null
    }

Returns an answer, mode (retrieval-only or llm-rag), numbered sources and whether a provider is configured. If no provider is configured, it returns matching evidence passages rather than inventing a generated answer.

## Summary

    POST /api/summarize
    {
      "document_id": "document-id",
      "max_sentences": 5
    }

Returns a lightweight extractive summary. It is not an LLM-generated abstract.

## Structured extraction

    POST /api/extract
    {
      "document_id": "document-id"
    }

Returns candidate email addresses, phone-like strings, dates, monetary amounts, reference IDs and URLs. All candidates should be checked against the source.

## Compare

    POST /api/compare
    {
      "document_ids": ["id-one", "id-two"]
    }

Accepts 2–6 documents. Returns lexical keyword overlap, common terms, unique terms and per-document extractive summaries. This is not a legal or semantic equivalence assessment.
