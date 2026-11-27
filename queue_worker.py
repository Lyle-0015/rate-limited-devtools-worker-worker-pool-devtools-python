"""A small release-job worker using Infrai's queue endpoints."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import requests


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiClient:
    # Application code imports this entry point as queue_worker.InfraiClient.
    def __init__(self, queue: str, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.queue = queue
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url

    def _post(self, path: str, body: dict[str, Any], idempotency_key: str | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        for attempt in range(4):
            response = requests.post(f"{self.base_url}{path}", json=body, headers=headers, timeout=20)
            envelope = response.json()
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if response.status_code == 429 and attempt < 3:
                    delay = float(response.headers.get("Retry-After", 2**attempt))
                    time.sleep(delay)
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_FAILED")), error, response.status_code)
            if response.status_code >= 500 and attempt < 3:
                time.sleep(2**attempt)
                continue
            return envelope.get("data") or {}
        raise InfraiError("REQUEST_FAILED", {"status": response.status_code}, response.status_code)

    def publish(self, payload: dict[str, Any], event_id: str) -> dict[str, Any]:
        return self._post("/v1/queue/publish", {"queue": self.queue, "payload": payload}, idempotency_key=event_id)

    def consume(self, max_messages: int = 1, visibility_timeout: int = 30) -> dict[str, Any]:
        return self._post("/v1/queue/consume", {"queue": self.queue, "max_messages": max_messages, "visibility_timeout": visibility_timeout})

    def ack(self, message_id: str) -> dict[str, Any]:
        return self._post("/v1/queue/ack", {"queue": self.queue, "message_id": message_id})


@dataclass(frozen=True)
class ReleaseJob:
    event_id: str
    service: str
    commit: str
    environment: str


def diagnostic_for(job: ReleaseJob, succeeded: bool) -> str:
    """Turn a release result into the short diagnostic shown to developers."""
    state = "released" if succeeded else "blocked"
    return f"{job.service}@{job.commit} {state} in {job.environment}"


def publish_build(client: InfraiClient, job: ReleaseJob) -> dict[str, Any]:
    return client.publish({"event_id": job.event_id, "kind": "release", "service": job.service, "commit": job.commit, "environment": job.environment}, job.event_id)


def process_once(client: InfraiClient, run_release) -> str | None:
    data = client.consume(max_messages=1, visibility_timeout=60)
    messages = data.get("messages") or []
    if not messages:
        return None
    message = messages[0]
    payload = message.get("payload") or {}
    job = ReleaseJob(payload["event_id"], payload["service"], payload["commit"], payload["environment"])
    succeeded = bool(run_release(job))
    client.ack(message["message_id"])
    return diagnostic_for(job, succeeded)


if __name__ == "__main__":
    client = InfraiClient(queue=os.environ["INFRAI_QUEUE"])
    print("queue worker ready; consume one release job with process_once(client, run_release)")
