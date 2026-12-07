# Mesma versão do Python da coleta (results/experimento/ambiente.json)
FROM python:3.12.16-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN git config --global --add safe.directory /app

CMD ["/bin/bash"]
