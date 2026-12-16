"""Recent authenticated doctor heartbeats, independent of bookable slots."""
from django.core.cache import caches
from redis.exceptions import RedisError


def record_presence(user):
    if user.role == "DOCTOR" and user.is_verified and user.is_active:
        try:
            caches["presence"].set(f"doctor:{user.pk}", 1, timeout=65)
        except RedisError:
            pass  # Presence must never interrupt signaling or booking.


def recent_doctors(doctors):
    keys = {f"doctor:{doc.user_id}": doc.pk for doc in doctors}
    try:
        return {keys[key] for key in caches["presence"].get_many(keys)}
    except RedisError:
        return set()
