FROM python:3.14-slim-trixie
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 app && useradd -u 10001 -g app -M app
COPY app.py VERSION ./
COPY static ./static
# G2M may check out files with umask 0077. Normalize image permissions,
# not the host checkout or the persistent data directory.
RUN chmod 0755 /app && chmod 0644 /app/app.py /app/VERSION && \
    find /app/static -type d -exec chmod 0755 {} + && \
    find /app/static -type f -exec chmod 0644 {} +
USER 10001:10001
# Fail the build rather than restart-loop if the runtime UID cannot read code.
RUN python -c "from pathlib import Path; compile(Path('/app/app.py').read_bytes(), '/app/app.py', 'exec'); Path('/app/VERSION').read_text(); [p.read_bytes() for p in Path('/app/static').rglob('*') if p.is_file()]"
EXPOSE 8080
CMD ["python","app.py"]
