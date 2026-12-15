import time

_store = {}


def get(key):
    hit = _store.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    return None


def put(key, value, ttl):
    _store[key] = (time.time() + ttl, value)
