from collections import Counter

from app.retrieval.evidence import terms


class Local:
    def __init__(self, rows, fixture=False):
        self.lines = {row.id: row for row in rows if row.layer == "parks"}
        self.collection = None
        if not fixture:
            import chromadb
            from chromadb.config import Settings
            from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
            from uuid import uuid4

            client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
            self.collection = client.create_collection(
                "permit-" + uuid4().hex, embedding_function=ONNXMiniLM_L6_V2(),
                configuration={"hnsw": {"space": "cosine"}},
            )
            self.collection.add(ids=list(self.lines), documents=[f"{row.topic}: {row.text}" for row in self.lines.values()],
                                metadatas=[{"line": row.id} for row in self.lines.values()])

    def search(self, text, district, when, k, intended):
        eligible = [row for row in self.lines.values() if row.valid(district, when)]
        if not eligible:
            return []
        if self.collection is None:
            mapped = terms(text) | set(intended)
            overlap = Counter(text.casefold().split())
            return sorted(eligible, key=lambda row: (row.topic not in mapped,
                          -sum(overlap[token] for token in row.text.casefold().split()), row.id))[:k]
        found = self.collection.query(query_texts=[text], n_results=min(k, len(eligible)),
                                      include=[], where={"line": {"$in": [row.id for row in eligible]}})
        return [self.lines[uid] for uid in found["ids"][0]]
