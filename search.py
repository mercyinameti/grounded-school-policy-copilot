import os
from datetime import date

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types

from version_filter import eligible_chunks, load_chunks

EMBED_MODEL = "gemini-embedding-001"
TOP_K = 3

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def embed_texts(texts, task_type):
    response = client.models.embed_content(
        model=EMBED_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    vectors = np.array([e.values for e in response.embeddings], dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / norms


def search(question, on_date, top_k=TOP_K):
    chunks = eligible_chunks(load_chunks(), on_date)
    chunk_vectors = embed_texts([chunk["text"] for chunk in chunks], "RETRIEVAL_DOCUMENT")
    query_vector = embed_texts([question], "RETRIEVAL_QUERY")[0]
    scores = chunk_vectors @ query_vector
    order = np.argsort(scores)[::-1][:top_k]
    return [(chunks[i], float(scores[i])) for i in order]


if __name__ == "__main__":
    results = search("How much is the late fee?", date(2027, 2, 10), top_k=3)
    for chunk, score in results:
        print(round(score, 3), chunk["chunk_id"], chunk["text"])