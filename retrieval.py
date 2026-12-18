import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import store


class Index:
    def __init__(self):
        self.lock = threading.Lock()
        self.reader = ThreadPoolExecutor(max_workers=1)
        self.worker = None
        self.documents = []

    def close(self):
        if self.worker and self.worker.poll() is None:
            self.worker.kill()
            self.worker.wait()
        self.worker = None
        self.documents = []

    def encode(self, texts):
        if self.worker is None:
            local = store.ROOT.parent / ".venv/Scripts/python.exe"
            python = os.getenv(
                "ENCODER_PYTHON", str(local) if local.exists() else sys.executable
            )
            self.worker = subprocess.Popen(
                [python, "-X", "utf8", str(store.ROOT / "encoder.py")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
        self.worker.stdin.write(json.dumps(texts) + "\n")
        self.worker.stdin.flush()
        line = self.reader.submit(self.worker.stdout.readline).result(timeout=120)
        if not line:
            raise RuntimeError("Encoder stopped")
        return np.asarray(json.loads(line))

    def search(self, question, refresh=False):
        documents = store.rules()
        if not documents:
            return []
        with self.lock:
            try:
                if refresh or documents != self.documents:
                    self.matrix = self.encode(
                        [r["title"] + "。" + r["body"] for r in documents]
                    )
                    self.documents = documents
                vector = self.encode(
                    ["为这个句子生成表示以用于检索相关文章：" + question]
                )[0]
                scores = self.matrix @ vector
                return [
                    dict(documents[i], score=round(float(scores[i]), 4))
                    for i in scores.argsort()[::-1]
                ]
            except Exception:
                self.close()
                raise


index = Index()
