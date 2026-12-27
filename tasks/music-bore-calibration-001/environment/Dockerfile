FROM python:3.11-slim AS base
RUN pip install --no-cache-dir numpy==2.2.6 pillow==11.3.0
WORKDIR /workspace
COPY assets/ /workspace/
CMD ["sleep", "infinity"]
