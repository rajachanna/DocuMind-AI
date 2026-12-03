"""Transparent BM25 retrieval and lightweight extractive analysis."""
import math
import re
from collections import Counter

STOPWORDS=set("""a an and are as at be been but by can could did do does for from had has have he her hers him his how i if in into is it its may me might more most my no not of on or our ours she should so than that the their them then there these they this those through to too up us was we were what when where which who why will with would you your""".split())

def tokenize(text):
    return [x.lower() for x in re.findall(r"[\w@.+-]+",str(text),flags=re.UNICODE)
            if len(x)>1 and x.lower() not in STOPWORDS]

def bm25_search(query,chunks,top_k=6):
    terms=tokenize(query)
    if not terms or not chunks:return []
    docs=[tokenize(x["content"]) for x in chunks]
    n=len(docs)
    avgdl=sum(map(len,docs))/max(n,1)
    frequencies=[Counter(x) for x in docs]
    df=Counter()
    for freq in frequencies:
        df.update(set(freq))
    k1,b=1.5,.75
    results=[]
    for row,tokens,freq in zip(chunks,docs,frequencies):
        score=0.0
        for term in set(terms):
            if term not in freq:continue
            idf=math.log(1+(n-df[term]+.5)/(df[term]+.5))
            f=freq[term]
            denom=f+k1*(1-b+b*len(tokens)/max(avgdl,1))
            score+=idf*(f*(k1+1)/denom)
        if score>0:
            item=dict(row)
            item["score"]=round(score,4)
            item["snippet"]=row["content"][:460].strip()
            results.append(item)
    results.sort(key=lambda x:(x["score"],-x.get("ordinal",0)),reverse=True)
    return results[:max(1,min(int(top_k),20))]

def summarize(text,max_sentences=5):
    raw=[x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+",text) if len(x.strip())>35]
    sentences=[];seen=set()
    for sentence in raw:
        key=re.sub(r"\W+"," ",sentence.lower()).strip()
        if key and key not in seen:
            seen.add(key);sentences.append(sentence)
    if not sentences:return text[:1000]
    terms=Counter(tokenize(text))
    ranked=[]
    for i,s in enumerate(sentences):
        words=tokenize(s)
        score=sum(math.log1p(terms[w]) for w in set(words))/max(math.sqrt(len(words)),1)
        score += .18 / math.sqrt(i+1)
        if len(words)<5:score*=.55
        ranked.append((score,i,s))
    chosen=sorted(sorted(ranked,key=lambda x:x[0],reverse=True)[:max(1,min(max_sentences,12))],key=lambda x:x[1])
    return " ".join(x[2] for x in chosen)

def keywords(text,limit=12):
    counts=Counter(tokenize(text))
    return [{"term":term,"count":count} for term,count in counts.most_common(limit)]

def extract_fields(text):
    def unique(pattern,flags=re.I):
        return list(dict.fromkeys(re.findall(pattern,text,flags)))[:30]
    emails=unique(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
    urls=unique(r"\bhttps?://[^\s<>()]+")
    phones=unique(r"(?<!\w)(?:\+?\d[\d .()/-]{7,}\d)(?!\w)")
    dates=unique(r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b")
    amounts=unique(r"(?:(?:USD|EUR|GBP|AUD|CAD|PKR|INR)\s?[\d,]+(?:\.\d{1,2})?|[$€£]\s?[\d,]+(?:\.\d{1,2})?)")
    references=unique(r"\b(?:invoice|inv|order|po|purchase order|contract|reference|ref)[\s:#-]*[A-Z0-9][A-Z0-9/-]{2,}\b")
    return {"emails":emails,"phone_candidates":phones,"dates":dates,
            "monetary_amounts":amounts,"references":references,"urls":urls}
