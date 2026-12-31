# -*- coding: utf-8 -*-
"""Rate-limited HTTP session shared by translation requests."""

import random
import threading
import time

import requests


class WebHandler(requests.Session):
    """Thread-aware requests session with a global request-rate limit."""

    RPM = 300.0
    MAX_ATTEMPTS = 2
    TIMEOUT = 4

    single_instance = None

    def __new__(cls, *args, **kwargs):
        if cls.single_instance is None:
            cls.single_instance = super(WebHandler, cls).__new__(cls)
        return cls.single_instance

    def __init__(self):
        if getattr(self, "_initialized", False):
            return
        super(WebHandler, self).__init__()
        self.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 6.3; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/86.0.4240.193 "
                "Safari/537.36"
            ),
            "Accept": "*/*",
            "Accept-Language": "en-US,en-GB; q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        })
        self._request_lock = threading.Lock()
        self._thread_local = threading.local()
        self._last_request = None
        self._initialized = True

    def _thread_session(self):
        session = getattr(self._thread_local, "session", None)
        if session is None:
            session = requests.Session()
            session.headers.update(self.headers)
            self._thread_local.session = session
        return session

    def _reserve_request_slot(self):
        now = time.time()
        wait_time = 0.0
        with self._request_lock:
            if (self._last_request is not None) and (self.RPM > 0.0):
                interval = 60.0 / (self.RPM * random.uniform(0.85, 1.0))
                slot = max(self._last_request, now)
                wait_time = max(0.0, slot - now)
                self._last_request = slot + interval
            else:
                self._last_request = now
        return wait_time

    def request(self, method, url, *args, **kwargs):
        kwargs.setdefault("timeout", self.TIMEOUT)
        last_exception = Exception("Undefined error.")

        for _ in range(self.MAX_ATTEMPTS):
            wait_time = self._reserve_request_slot()
            if wait_time > 0.0:
                time.sleep(wait_time)
            try:
                # Each thread reuses its own session. The shared lock only
                # reserves the rate-limit slot and is never held during I/O,
                # so background UI batches cannot block dialogue filtering.
                response = self._thread_session().request(
                    method, url, *args, **kwargs
                )
                response.raise_for_status()
                return response
            except Exception as ex:
                last_exception = ex

        raise last_exception
