import time
import urllib.error
import urllib.request
from .models import Check, Status, now


class SiteChecker:
    """Проверка одного сайта по HTTP."""

    def __init__(self, slow_ms=800, timeout=10.0, user_agent="HealthDash/0.1"):
        self.slow_ms = slow_ms
        self.timeout = timeout
        self.user_agent = user_agent

    def check(self, site): 
        if site.id is None:
            raise ValueError("сайт без id: " + site.name)

        when = now()
        req = urllib.request.Request(
            site.url,
            method="GET",
            headers={"User-Agent": self.user_agent, "Accept": "*/*"},
        )

        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                code = int(resp.status)
                resp.read(1024)  # чтобы latency считалась честнее
            ms = int((time.time() - t0) * 1000)
            status, detail = self._status(code, ms)
            return Check(site.id, status, when, code, ms, detail)

        except urllib.error.HTTPError as e:
            ms = int((time.time() - t0) * 1000)
            code = int(e.code)
            status, detail = self._status(code, ms)
            return Check(site.id, status, when, code, ms, detail)

        except Exception as e:
            ms = int((time.time() - t0) * 1000)
            if ms <= 0:
                ms = None

            return Check(
                site.id,
                Status.DOWN,
                when,
                None,
                ms,
                "error: " + type(e).__name__ + ": " + str(e),
            )

    def _status(self, code, ms):
        if code >= 400:
            return Status.DOWN, str(code)
        
        if ms > self.slow_ms:
            return Status.SLOW, f"{code} - {ms} ms"
        
        return Status.UP, f"{code} - {ms} ms"
