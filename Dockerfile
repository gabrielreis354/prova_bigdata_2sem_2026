FROM python:3.10-slim-bookworm

# JDK 17 para o Spark; procps fornece o "ps" usado pelos scripts do Spark
RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jdk-headless procps \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s "$(dirname "$(dirname "$(readlink -f "$(which java)")")")" /opt/java

ENV JAVA_HOME=/opt/java \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SPARK_LOCAL_IP=127.0.0.1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# garante execução mesmo que o checkout tenha perdido o bit +x ou usado CRLF
RUN sed -i 's/\r$//' run.sh && chmod +x run.sh

EXPOSE 8000
