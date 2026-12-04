FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 app && useradd -u 10001 -g app -M app
COPY app.py VERSION ./
COPY static ./static
USER 10001:10001
EXPOSE 8080
CMD ["python","app.py"]
