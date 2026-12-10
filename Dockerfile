FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY . .
EXPOSE 8080
CMD ["python3", "-m", "railwatch", "--db", "/state/railwatch.sqlite", "serve", "--bind", "0.0.0.0"]
