import re
from typing import Iterable

def _split_long(text: str, size: int, overlap: int) -> list[str]:
    result=[]
    start=0
    length=len(text)
    while start<length:
        end=min(start+size,length)
        if end<length:
            boundary=max(text.rfind("\n",start+size//2,end),
                         text.rfind(". ",start+size//2,end),
                         text.rfind(" ",start+size//2,end))
            if boundary>start:
                end=boundary+1
        piece=text[start:end].strip()
        if piece: result.append(piece)
        if end>=length: break
        start=max(start+1,end-overlap)
    return result

def build_chunks(segments: Iterable[dict], size: int=1200, overlap: int=160) -> list[dict]:
    if size<200 or overlap<0 or overlap>=size:
        raise ValueError("Invalid chunk size or overlap")
    chunks=[]
    for segment in segments:
        text=str(segment.get("text","")).strip()
        if not text: continue
        locator=str(segment.get("locator","Document"))
        for piece in _split_long(text,size,overlap):
            chunks.append({"content":piece,"locator":locator,
                           "token_count":len(re.findall(r"\w+",piece,flags=re.UNICODE))})
    return chunks
