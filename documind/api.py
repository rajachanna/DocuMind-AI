"""FastAPI application for local document intelligence."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI,File,HTTPException,UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse,JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

from .config import DB_PATH,MAX_UPLOAD_BYTES,MAX_DOCUMENTS
from .database import Database,DuplicateDocument,DocumentNotFound
from .llm import configured
from .parsers import DocumentError
from .service import DocuMindService

WEB_DIR=Path(__file__).resolve().parents[1]/"web"
db=Database(DB_PATH)
service=DocuMindService(db)

@asynccontextmanager
async def lifespan(app):
    yield

app=FastAPI(title="DocuMind AI",version="0.1.0",description="Local-first document intelligence with retrieval-grounded answers.",
            docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
app.add_middleware(GZipMiddleware,minimum_size=900)

def HTTPExceptionResponse(status,detail):
    return JSONResponse(status_code=status,content={"detail":detail})

@app.middleware("http")
async def security_headers(request,call_next):
    if request.url.path=="/api/upload":
        raw_length=request.headers.get("content-length")
        if raw_length:
            try:
                if int(raw_length)>MAX_UPLOAD_BYTES+1_000_000:
                    return HTTPExceptionResponse(413,"Upload request exceeds the configured limit.")
            except ValueError:
                return HTTPExceptionResponse(400,"Invalid Content-Length header.")
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"]="no-store"
    if request.url.path=="/" or request.url.path.startswith("/static/"):
        response.headers["Content-Security-Policy"]=(
          "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
          "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    return response


class AskRequest(BaseModel):
    question:str=Field(min_length=3,max_length=2000)
    document_ids:list[str]|None=Field(default=None,max_length=100)

class SearchRequest(BaseModel):
    query:str=Field(min_length=2,max_length=1000)
    document_ids:list[str]|None=Field(default=None,max_length=100)
    top_k:int=Field(default=6,ge=1,le=20)

class DocumentSelection(BaseModel):
    document_ids:list[str]=Field(min_length=2,max_length=6)

class SummaryRequest(BaseModel):
    document_id:str
    max_sentences:int=Field(default=5,ge=1,le=12)

class ExtractRequest(BaseModel):
    document_id:str

@app.get("/",include_in_schema=False)
def index():return FileResponse(WEB_DIR/"index.html")

@app.get("/api/health")
def health():
    return {"ok":True,"name":"DocuMind AI","version":"0.1.0","mode":"local-first",
            "llm_configured":configured(),"supported_formats":["PDF","DOCX","XLSX","PPTX","CSV","TXT","MD"],
            "max_upload_mb":MAX_UPLOAD_BYTES//(1024*1024),"document_limit":MAX_DOCUMENTS}

@app.get("/api/documents")
def list_documents():
    return {"documents":db.list_documents(),"total":db.count_documents()}

@app.post("/api/upload")
async def upload_document(file:UploadFile=File(...)):
    try:
        if not file.filename:raise HTTPException(400,"A filename is required.")
        data=await file.read(MAX_UPLOAD_BYTES+1)
        if len(data)>MAX_UPLOAD_BYTES:raise HTTPException(413,f"File exceeds {MAX_UPLOAD_BYTES//(1024*1024)} MB.")
        result=service.upload(file.filename,data)
        result.pop("content_text",None);result.pop("sha256",None)
        return {"document":result,"message":"Document extracted, chunked and indexed locally."}
    except DuplicateDocument as exc:raise HTTPException(409,str(exc)) from exc
    except DocumentError as exc:raise HTTPException(422,str(exc)) from exc
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    finally:await file.close()

@app.get("/api/documents/{document_id}")
def get_document(document_id:str):
    try:
        doc=db.get_document(document_id)
        content=doc.pop("content_text")
        doc.pop("sha256",None)
        doc["preview"]=content[:16000]
        return {"document":doc}
    except DocumentNotFound:raise HTTPException(404,"Document not found.")

@app.delete("/api/documents/{document_id}")
def delete_document(document_id:str):
    if not db.delete_document(document_id):raise HTTPException(404,"Document not found.")
    return {"deleted":True,"document_id":document_id}

@app.post("/api/search")
def search_documents(payload:SearchRequest):
    try:
        hits=service.search(payload.query,payload.document_ids,payload.top_k)
        return {"query":payload.query,"results":[
          {"document_id":x["document_id"],"filename":x["filename"],"locator":x["locator"],
           "snippet":x["snippet"],"score":x["score"]} for x in hits]}
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

@app.post("/api/ask")
def ask_documents(payload:AskRequest):
    try:return service.ask(payload.question,payload.document_ids)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    except RuntimeError as exc:raise HTTPException(502,str(exc)) from exc

@app.post("/api/summarize")
def summarize_document(payload:SummaryRequest):
    try:return service.summarize_document(payload.document_id,payload.max_sentences)
    except DocumentNotFound:raise HTTPException(404,"Document not found.")

@app.post("/api/extract")
def extract_document_fields(payload:ExtractRequest):
    try:return service.extract_document_fields(payload.document_id)
    except DocumentNotFound:raise HTTPException(404,"Document not found.")

@app.post("/api/compare")
def compare_documents(payload:DocumentSelection):
    try:return service.compare_documents(payload.document_ids)
    except DocumentNotFound:raise HTTPException(404,"One or more selected documents were not found.")
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

# Serve the same frontend from FastAPI and from the repository's static Pages deployment.
# API routes above take precedence over this final static mount.
app.mount("/",StaticFiles(directory=WEB_DIR,html=True),name="web")
