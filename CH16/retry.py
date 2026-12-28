import random, time
 
 
def backoff(n, base=1.0, cap=30.0):
    """第n次重试前的等待：封顶的指数增长，再在区间内随机取值"""
    return random.uniform(0, min(cap, base * 2 ** n))
 
 
def call_with_retry(fn, classify, max_attempts=4, deadline=60.0,
                    sleep=time.sleep, now=time.monotonic):
    """classify(异常)返回 'transient' / 'permanent' / 'unknown'"""
    if max_attempts < 1 or deadline <= 0:
        raise ValueError("次数和时限必须为正")
    t0, last, attempts = now(), None, 0
    for n in range(max_attempts):
        if now() - t0 >= deadline:
            break
        attempts = n + 1
        try:
            return {"status": "ok", "value": fn(), "attempts": n + 1}
        except Exception as e:
            kind, last = classify(e), e
            if kind != "transient":  # 永久错误不重试；状态不明先对账
                return {"status": kind, "error": last, "attempts": n + 1}
            wait = backoff(n)
            if n + 1 >= max_attempts or now() - t0 + wait > deadline:
                break
            sleep(wait)
    return {"status": "exhausted", "error": last, "attempts": attempts}
