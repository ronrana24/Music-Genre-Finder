FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN python -c "from transformers import AutoFeatureExtractor, AutoModelForAudioClassification; \
    AutoFeatureExtractor.from_pretrained('mtg-upf/discogs-maest-30s-pw-129e', trust_remote_code=True); \
    AutoModelForAudioClassification.from_pretrained('mtg-upf/discogs-maest-30s-pw-129e', trust_remote_code=True)"

COPY . .

RUN mkdir -p /app/data/uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
