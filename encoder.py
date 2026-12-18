import json
import os
import sys
from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    os.getenv("BGE_PATH", "BAAI/bge-small-zh-v1.5"),
    revision="7999e1d3359715c523056ef9478215996d62a620",
    local_files_only=True,
    device="cpu",
)
for line in sys.stdin:
    embeddings = model.encode(
        json.loads(line), normalize_embeddings=True, show_progress_bar=False
    )
    print(json.dumps(embeddings.tolist()), flush=True)
