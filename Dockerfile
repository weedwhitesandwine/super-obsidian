FROM python:3.12-slim
RUN pip install --no-cache-dir pillow==11.3.0
WORKDIR /app
COPY super_obsidian.py ./
CMD ["python", "-u", "super_obsidian.py"]
