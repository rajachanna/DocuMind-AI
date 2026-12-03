# Deployment

## Local development (recommended)

    python -m venv .venv
    # Windows PowerShell: .venv\Scripts\Activate.ps1
    # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    python server.py

Open http://127.0.0.1:8000.

The server loads .env when started with python server.py. If you invoke Uvicorn directly, export the variables in your shell or use Uvicorn's environment-file option.

## Docker

    docker compose up --build

The provided Compose configuration binds to 127.0.0.1:8000 on the host and persists SQLite in a named Docker volume called documind_data. Do not change this to a public interface without implementing authentication, TLS, rate limits, tenant isolation and monitoring.

## Optional LLM

Configure the following values in the server environment:

    LLM_BASE_URL=https://your-provider.example/v1
    LLM_API_KEY=your-private-key
    LLM_MODEL=your-chat-model

The provider must support an OpenAI-compatible chat-completions endpoint. Keep the API key on the server only. Retrieved excerpts and questions are sent to the configured provider during generated Q&A.

## GitHub Pages preview

The workflow .github/workflows/pages.yml publishes the web/ directory. The static site uses two fictional sample documents and a local-only JavaScript preview mode. It cannot upload real files or access the Python database. Run the backend locally for actual document processing.

## Persistence

Default database: data/documind.sqlite3. Back up the database using a consistent SQLite backup method. Deleting a document through the app removes its extracted text and chunks. The application does not retain original uploaded files.
