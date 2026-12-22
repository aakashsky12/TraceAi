from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def retrieve(query,files,limit=6):
    chunks=[]
    for f in files or []:
        lines=f["content"].splitlines()
        for start in range(0,len(lines),35):
            block="\n".join(lines[start:start+45])[:5000]
            if block.strip():
                chunks.append({"path":f["path"],"start_line":start+1,"end_line":min(start+45,len(lines)),"text":block})
    if not chunks or not query.strip(): return []
    # Lexical retrieval: transparent, lightweight and offline. Not a dense embedding model.
    try:
        matrix=TfidfVectorizer(token_pattern=r"(?u)\b[\w.]+\b",max_features=12000,ngram_range=(1,2)).fit_transform([c["path"]+" "+c["text"] for c in chunks]+[query])
    except ValueError: return []
    scores=cosine_similarity(matrix[-1],matrix[:-1]).ravel()
    order=sorted(range(len(chunks)),key=lambda i:(-scores[i],i))
    return [dict(chunks[i],id=f"C{rank:02d}",similarity=round(float(scores[i]),4)) for rank,i in enumerate([i for i in order if scores[i]>0][:limit],1)]
