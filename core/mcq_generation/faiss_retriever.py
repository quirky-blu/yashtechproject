import pickle
from pathlib import Path
import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


class FAISSRetriever:
    def __init__(self, db_root="vector_db"):
        if os.path.isabs(db_root):
            self.db_root = Path(db_root)
        else:
            self.db_root = Path(__file__).resolve().parents[1] / db_root
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        # cache loaded indexes
        self.index_cache = {}
        self.meta_cache = {}

    def load_db(self, db_name):
        """Load a FAISS database once."""

        if db_name in self.index_cache:
            return

        folder = self.db_root / db_name

        index_path = folder / "index.faiss"
        meta_path = folder / "metadata.pkl"

        if not index_path.exists():
            raise FileNotFoundError(index_path)

        self.index_cache[db_name] = faiss.read_index(str(index_path))

        with open(meta_path, "rb") as f:
            self.meta_cache[db_name] = pickle.load(f)

    def search(self, db_name, query, k=3):
        """Search one FAISS database."""

        self.load_db(db_name)

        index = self.index_cache[db_name]
        metadata = self.meta_cache[db_name]

        emb = self.model.encode([query]).astype(np.float32)
        faiss.normalize_L2(emb)

        D, I = index.search(emb, k)

        results = []

        for score, idx in zip(D[0], I[0]):

            if idx == -1:
                continue

            row = metadata[idx].copy()

            row["score"] = float(score)
            row["database"] = db_name

            results.append(row)

        return results

    def retrieve(self, routing_json):
        """
        routing_json example:

        {
            "dbs_to_search":[
                "physics",
                "biology"
            ],

            "physics":[
                "Newton's Laws",
                "Momentum"
            ],

            "biology":[
                "DNA",
                "RNA"
            ]
        }
        """

        if not routing_json.get("dbs_to_search"):
            return []

        final_chunks = []

        for db in routing_json.get("dbs_to_search", []):
            topics = routing_json.get(db, [])[:5]
            if not topics:
                continue

            for topic in topics:
                chunks = self.search(
                    db_name=db,
                    query=topic,
                    k=5
                )

                for c in chunks:
                    c["topic"] = topic

                final_chunks.extend(chunks)

                if len(final_chunks) >= 6:
                    break

            if len(final_chunks) >= 6:
                break

        # remove duplicates
        seen = set()
        unique = []

        for chunk in final_chunks:

            key = chunk["text"]

            if key in seen:
                continue

            seen.add(key)
            unique.append(chunk)

        # highest similarity first
        unique.sort(
            key=lambda x: x["score"],
            reverse=True
        )

        return unique[:6]