FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
RUN mkdir /data && chown 10001:10001 /data
COPY app.py tools.py .
USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
