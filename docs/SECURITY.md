# Security notes

## Current safeguards

- Default server binds to loopback (127.0.0.1).
- File type allowlist and 20 MB upload limit.
- Safe basename handling; archive path traversal checks for Office files.
- ZIP entry count and expanded-size limits.
- PDF page, spreadsheet row, presentation slide and extracted-text limits.
- Exact-file SHA-256 duplicate detection.
- No original uploaded binaries retained by default.
- Parameterized SQLite queries and foreign-key cascade on delete.
- No browser-side LLM key or secret.
- LLM base URL must use HTTPS, except localhost development endpoints.
- Security headers and a restrictive same-origin content security policy on the application shell.
- Upload request Content-Length limit.

## Important deployment boundary

This is a local-first development and portfolio MVP. It does not yet include login, API authentication, tenant isolation, CSRF tokens, per-user quotas, a malware scanning service, encryption at rest, audit retention or a hardened public deployment profile.

Do not bind to 0.0.0.0 or publish the service to the internet without adding and reviewing these controls. A private network alone is not a substitute for authentication.

## LLM data flow

When LLM_BASE_URL, LLM_API_KEY and LLM_MODEL are all configured, the selected question and retrieved document excerpts are sent to that external provider. If no provider is configured, Q&A remains retrieval-only and returns source excerpts. Never upload documents unless you have permission to process them and have checked the provider's data terms.

## File handling

Only supported file formats are parsed. Office ZIP containers are checked for required members, path traversal, file count and expanded size. Original file bytes are parsed in memory and are not stored by this application. Extracted text is stored in SQLite until the user deletes the document or removes the database.

## OCR

Scanned PDFs are not OCR'd. They are rejected with an explanatory message if no text layer is available. OCR must be added with separate resource limits and malware/security review before accepting arbitrary image-heavy documents.
