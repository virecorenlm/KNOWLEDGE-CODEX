FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV BACKEND_URL=http://backend:8100
ENV LOG_LEVEL=INFO

# MCP runs over stdio — no port exposed
# Claude Desktop launches this process directly
CMD ["python", "-m", "mcp.main"]
