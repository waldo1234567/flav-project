FROM public.ecr.aws/lambda/python:3.12

ENV HF_HUB_DISABLE_SYMLINKS="1"

RUN pip3 install torch --index-url https://download.pytorch.org/whl/cpu

RUN pip3 install safetensors sentence-transformers faiss-cpu boto3 requests typer rich

RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; SentenceTransformer('all-MiniLM-L6-v2').save('/opt/minilm-model'); CrossEncoder('cross-encoder/nli-deberta-v3-small').save_pretrained('/opt/nli-model')"

ENV HF_HOME="/tmp"
ENV TRANSFORMERS_CACHE="/tmp"
ENV HF_HUB_OFFLINE="1"

ENV MODEL_DIR=/opt/minilm-model
ENV NLI_MODEL_DIR=/opt/nli-model

COPY src/shared/ /var/task/shared/
COPY infra/lambdas/ /var/task/lambdas/

ENV PYTHONPATH="/var/task:/var/task/shared"