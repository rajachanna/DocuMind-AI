import hashlib
import re
from collections import Counter

from .chunking import build_chunks
from .config import MAX_DOCUMENTS
from .database import Database,DuplicateDocument,DocumentNotFound
from .llm import configured,generate_answer
from .parsers import extract_document
from .retrieval import bm25_search,extract_fields,keywords,summarize,tokenize

class DocuMindService:
    def __init__(self,database:Database):
        self.db=database

    def upload(self,filename,data):
        if self.db.count_documents()>=MAX_DOCUMENTS:
            raise ValueError(f"Document library limit reached ({MAX_DOCUMENTS}). Delete a document before adding another.")
        parsed=extract_document(filename,data)
        chunks=build_chunks(parsed["segments"])
        if not chunks:raise ValueError("No searchable text chunks could be created.")
        digest=hashlib.sha256(data).hexdigest()
        return self.db.add_document(parsed,len(data),digest,chunks)

    def search(self,query,document_ids=None,top_k=6):
        query=str(query or "").strip()
        if len(query)<2:raise ValueError("Enter at least two characters to search.")
        if len(query)>1000:raise ValueError("Search query is too long.")
        chunks=self.db.get_chunks(document_ids)
        return bm25_search(query,chunks,top_k)

    def ask(self,question,document_ids=None):
        question=str(question or "").strip()
        if len(question)<3:raise ValueError("Ask a question with at least three characters.")
        if len(question)>2000:raise ValueError("Question is too long.")
        sources=self.search(question,document_ids,top_k=7)
        if not sources:
            return {"answer":"I couldn't find relevant passages in the selected documents. Try different keywords or upload a document containing the information.",
                    "mode":"retrieval-only","sources":[],"llm_configured":configured()}
        answer=generate_answer(question,sources)
        mode="llm-rag" if answer else "retrieval-only"
        if not answer:
            excerpts=[]
            for i,s in enumerate(sources[:4],1):
                excerpts.append(f"[{i}] {s['filename']} · {s['locator']}: “{s['content'][:620].strip()}”")
            answer=("No language model is configured, so this is an evidence-retrieval result rather than a generated answer. "
                    "Review these matching passages:\n\n"+"\n\n".join(excerpts))
        public_sources=[{"citation":i,"document_id":s["document_id"],"filename":s["filename"],
                         "locator":s["locator"],"snippet":s["snippet"],"score":s["score"]}
                        for i,s in enumerate(sources,1)]
        return {"answer":answer,"mode":mode,"sources":public_sources,"llm_configured":configured()}

    def summarize_document(self,doc_id,max_sentences=5):
        doc=self.db.get_document(doc_id)
        return {"document_id":doc_id,"filename":doc["filename"],
                "summary":summarize(doc["content_text"],max_sentences),
                "method":"extractive","note":"Extractive summary. Configure an LLM to generate a more fluent, context-aware summary."}

    def extract_document_fields(self,doc_id):
        doc=self.db.get_document(doc_id)
        return {"document_id":doc_id,"filename":doc["filename"],
                "fields":extract_fields(doc["content_text"]),
                "method":"pattern-based","note":"Candidates are extracted by patterns and should be verified against the source."}

    def compare_documents(self,document_ids):
        ids=list(dict.fromkeys(document_ids or []))
        if not 2<=len(ids)<=6:raise ValueError("Select between 2 and 6 documents to compare.")
        docs=[self.db.get_document(x) for x in ids]
        counters=[Counter(tokenize(d["content_text"])) for d in docs]
        vocab=[set(x) for x in counters]
        common=set.intersection(*vocab) if vocab else set()
        union=set.union(*vocab) if vocab else set()
        shared=[{"term":term,"total_count":sum(c[term] for c in counters)}
                for term in sorted(common,key=lambda t:sum(c[t] for c in counters),reverse=True)[:20]]
        per_doc=[]
        for doc,counter in zip(docs,counters):
            unique=counter.copy()
            for other in counters:
                if other is not counter:
                    for term in other:unique.pop(term,None)
            per_doc.append({"document_id":doc["id"],"filename":doc["filename"],
                "characters":doc["extracted_chars"],"unique_keywords":[{"term":t,"count":n} for t,n in unique.most_common(10)],
                "summary":summarize(doc["content_text"],3)})
        return {"documents":per_doc,"shared_keywords":shared,
                "keyword_overlap_ratio":round(len(common)/max(len(union),1),3),
                "method":"lexical","note":"Keyword overlap is lexical, not a legal, financial or semantic equivalence assessment."}
