import sqlite3
import uuid
from pathlib import Path
from datetime import datetime,timezone

class DuplicateDocument(Exception):pass
class DocumentNotFound(Exception):pass

def now():return datetime.now(timezone.utc).isoformat(timespec="seconds")

class Database:
    def __init__(self,path):
        self.path=str(path)
        Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        self.initialize()

    def connect(self):
        c=sqlite3.connect(self.path,timeout=15)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=15000")
        return c

    def initialize(self):
        with self.connect() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
            CREATE TABLE IF NOT EXISTS documents(
              id TEXT PRIMARY KEY, filename TEXT NOT NULL, extension TEXT NOT NULL,
              size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL UNIQUE,
              extracted_chars INTEGER NOT NULL, page_count INTEGER NOT NULL DEFAULT 0,
              uploaded_at TEXT NOT NULL, content_text TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
              ordinal INTEGER NOT NULL, content TEXT NOT NULL, locator TEXT NOT NULL,
              token_count INTEGER NOT NULL,
              UNIQUE(document_id,ordinal)
            );
            CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id,ordinal);
            CREATE INDEX IF NOT EXISTS idx_documents_uploaded ON documents(uploaded_at);
            """)

    def count_documents(self):
        with self.connect() as c:return c.execute("SELECT COUNT(*) FROM documents").fetchone()[0]

    def add_document(self,parsed,size_bytes,sha256,chunks):
        doc_id=uuid.uuid4().hex
        full_text="\n\n".join(x["text"].strip() for x in parsed["segments"] if x["text"].strip())
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM documents WHERE sha256=?",(sha256,)).fetchone():
                c.rollback();raise DuplicateDocument("This exact file has already been uploaded.")
            c.execute("""INSERT INTO documents
              (id,filename,extension,size_bytes,sha256,extracted_chars,page_count,uploaded_at,content_text)
              VALUES(?,?,?,?,?,?,?,?,?)""",
              (doc_id,parsed["filename"],parsed["extension"],size_bytes,sha256,
               parsed["character_count"],parsed["page_count"],now(),full_text))
            c.executemany("""INSERT INTO chunks(document_id,ordinal,content,locator,token_count)
              VALUES(?,?,?,?,?)""",[(doc_id,i,x["content"],x["locator"],x["token_count"]) for i,x in enumerate(chunks)])
            c.commit()
        return self.get_document(doc_id)

    def list_documents(self):
        with self.connect() as c:
            rows=c.execute("""SELECT d.id,d.filename,d.extension,d.size_bytes,d.sha256,
                d.extracted_chars,d.page_count,d.uploaded_at,COUNT(ch.id) AS chunk_count
                FROM documents d LEFT JOIN chunks ch ON ch.document_id=d.id
                GROUP BY d.id ORDER BY d.uploaded_at DESC""").fetchall()
            return [dict(x) for x in rows]

    def get_document(self,doc_id):
        with self.connect() as c:
            row=c.execute("""SELECT d.*,COUNT(ch.id) AS chunk_count FROM documents d
                LEFT JOIN chunks ch ON ch.document_id=d.id WHERE d.id=? GROUP BY d.id""",(doc_id,)).fetchone()
            if not row:raise DocumentNotFound(doc_id)
            return dict(row)

    def get_chunks(self,document_ids=None):
        with self.connect() as c:
            if document_ids:
                ids=list(dict.fromkeys(document_ids))
                if not ids:return []
                marks=",".join("?" for _ in ids)
                rows=c.execute(f"""SELECT ch.id,ch.document_id,ch.ordinal,ch.content,ch.locator,ch.token_count,
                    d.filename,d.extension FROM chunks ch JOIN documents d ON d.id=ch.document_id
                    WHERE ch.document_id IN ({marks}) ORDER BY ch.document_id,ch.ordinal""",ids).fetchall()
            else:
                rows=c.execute("""SELECT ch.id,ch.document_id,ch.ordinal,ch.content,ch.locator,ch.token_count,
                    d.filename,d.extension FROM chunks ch JOIN documents d ON d.id=ch.document_id
                    ORDER BY ch.document_id,ch.ordinal""").fetchall()
            return [dict(x) for x in rows]

    def delete_document(self,doc_id):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            cur=c.execute("DELETE FROM documents WHERE id=?",(doc_id,))
            c.commit()
            return cur.rowcount>0
