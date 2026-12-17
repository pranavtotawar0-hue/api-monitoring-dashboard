# Stage 1: build the React app into plain HTML, CSS and JavaScript files
FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: the Python server, which also serves the files built above
FROM python:3.12-slim
WORKDIR /app
# Requirements are copied first so Docker can reuse this layer when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py config.py monitor.py ./
COPY database/ database/
COPY services/ services/
COPY demo/ demo/
COPY --from=frontend /frontend/dist frontend/dist
EXPOSE 8000
# One worker on purpose: each worker would start its own scheduler
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
