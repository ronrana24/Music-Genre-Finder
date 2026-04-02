import torch
import numpy as np
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification
from functools import lru_cache

MODEL_ID = "mtg-upf/discogs-maest-30s-pw-129e"
SAMPLE_RATE = 16_000
CHUNK_SECONDS = 30


@lru_cache(maxsize=1)
def load_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    extractor = AutoFeatureExtractor.from_pretrained(MODEL_ID, trust_remote_code=True)
    model = AutoModelForAudioClassification.from_pretrained(MODEL_ID, trust_remote_code=True)
    model.to(device).eval()
    return extractor, model, device


def predict(audio: np.ndarray, top_k: int = 5) -> list[dict]:
    extractor, model, device = load_model()
    chunk_size = SAMPLE_RATE * CHUNK_SECONDS
    chunks = _chunk_audio(audio, chunk_size)
    all_logits = []

    for chunk in chunks:
        inputs = extractor(
            chunk, sampling_rate=SAMPLE_RATE, return_tensors="pt"
        )
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.no_grad():
            logits = model(**inputs).logits
        all_logits.append(logits.cpu())

    avg_logits = torch.stack(all_logits).mean(dim=0)
    probs = torch.sigmoid(avg_logits).squeeze()
    top = probs.topk(top_k)

    return [
        {
            "genre": model.config.id2label[idx.item()],
            "confidence": round(probs[idx].item() * 100, 2),
        }
        for idx in top.indices
    ]


def _chunk_audio(audio: np.ndarray, chunk_size: int) -> list[np.ndarray]:
    if len(audio) < chunk_size:
        return [np.pad(audio, (0, chunk_size - len(audio)))]
    return [
        audio[i : i + chunk_size]
        for i in range(0, len(audio) - chunk_size + 1, chunk_size)
    ]
