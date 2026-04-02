from upstash_redis import Redis
from app.core.config import settings

redis = Redis(url=f"https://{settings.REDIS_HOST}", token=settings.REDIS_TOKEN)
