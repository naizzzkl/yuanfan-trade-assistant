FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY package*.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY web.jsx web.css ./
RUN npm run build

FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DO_NOT_TRACK=true OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libmagic1 curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m venv /opt/bge && /opt/bge/bin/pip install --no-cache-dir torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu && /opt/bge/bin/pip install --no-cache-dir sentence-transformers==5.4.1 transformers==5.5.4
ENV ENCODER_PYTHON=/opt/bge/bin/python HF_HOME=/opt/hf
RUN /opt/bge/bin/python -c "from huggingface_hub import snapshot_download; snapshot_download('BAAI/bge-small-zh-v1.5', revision='7999e1d3359715c523056ef9478215996d62a620',allow_patterns=['*.json','*.txt','*.safetensors'])"
ENV HF_HUB_OFFLINE=1
COPY --from=ui /ui/dist ./dist
COPY app.py agent.py business.py encoder.py flow.py retrieval.py store.py evaluate.py mcp_tools.py index.html ./
RUN useradd --create-home runner && chown -R runner:runner /app /opt/hf
USER runner
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8098"]
