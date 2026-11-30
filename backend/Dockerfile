FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
COPY campusassist campusassist
# data/ and models/ are mounted as volumes (see docker-compose.yml)
EXPOSE 8000
CMD ["uvicorn", "campusassist.api:app", "--host", "0.0.0.0", "--port", "8000"]
