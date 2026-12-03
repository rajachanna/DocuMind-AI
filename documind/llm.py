"""Optional OpenAI-compatible chat-completions adapter; never required for local search."""
import json
import urllib.error
import urllib.request

from .config import LLM_BASE_URL,LLM_API_KEY,LLM_MODEL,LLM_TIMEOUT_SECONDS

def configured():
    return bool(LLM_BASE_URL and LLM_API_KEY and LLM_MODEL)

def generate_answer(question,sources):
    if not configured():return None
    if not LLM_BASE_URL.startswith(("https://","http://127.0.0.1","http://localhost")):
        raise RuntimeError("LLM_BASE_URL must use HTTPS, except for a local development endpoint.")
    context="\n\n".join(
        f"[{i}] File: {s['filename']} | Location: {s['locator']}\n{s['content']}"
        for i,s in enumerate(sources,1))
    payload={"model":LLM_MODEL,"temperature":0.1,"messages":[
        {"role":"system","content":(
          "You are DocuMind, a careful document-grounded assistant. Answer only from the supplied document excerpts. "
          "Cite every factual statement with the supplied bracket citations such as [1]. "
          "If the excerpts do not establish an answer, say what is missing. Never invent facts, dates, amounts or sources. "
          "Distinguish an inference from an explicit statement. Keep the answer concise and useful.")},
        {"role":"user","content":f"Question: {question}\n\nDocument evidence:\n{context}"}]}
    req=urllib.request.Request(
        LLM_BASE_URL+"/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization":"Bearer "+LLM_API_KEY,
                 "Content-Type":"application/json","Accept":"application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req,timeout=LLM_TIMEOUT_SECONDS) as response:
            data=json.loads(response.read(2_000_000))
        answer=data["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip():raise RuntimeError("The language model returned an empty answer.")
        return answer.strip()
    except urllib.error.HTTPError as exc:
        detail=exc.read(1000).decode("utf-8","replace")
        raise RuntimeError(f"LLM provider returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError,TimeoutError) as exc:
        raise RuntimeError("Could not reach the configured language model provider.") from exc
    except (KeyError,IndexError,TypeError,ValueError) as exc:
        raise RuntimeError("The configured language model returned an unexpected response.") from exc
