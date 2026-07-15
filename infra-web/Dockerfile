FROM python:3.12-slim

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

RUN curl -sLo /usr/local/bin/ttyd https://github.com/tsl0922/ttyd/releases/download/1.7.7/ttyd.x86_64 && \
    chmod +x /usr/local/bin/ttyd

RUN useradd -m -s /bin/bash flavuser

WORKDIR /home/flavuser

RUN pip install --no-cache-dir typer rich requests boto3 numpy faiss-cpu prompt_toolkit

COPY src/cli/ ./src/cli/

RUN echo '#!/bin/bash\npython /home/flavuser/src/cli/main.py "$@"' > /usr/local/bin/flav && chmod +x /usr/local/bin/flav

COPY infra-web/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

USER flavuser

EXPOSE 7681
CMD ["/usr/local/bin/entrypoint.sh"]