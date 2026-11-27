from queue_worker import ReleaseJob, diagnostic_for


def test_diagnostic_shows_release_decision():
    job = ReleaseJob("evt-7", "checkout-web", "abc123", "staging")
    assert diagnostic_for(job, True) == "checkout-web@abc123 released in staging"
    assert diagnostic_for(job, False) == "checkout-web@abc123 blocked in staging"


def test_queue_requests_and_release_round_trip(monkeypatch):
    from queue_worker import InfraiClient, process_once, publish_build

    calls = []
    job = ReleaseJob("evt-7", "checkout-web", "abc123", "staging")
    payload = {}

    def post(url, json, headers, timeout):
        calls.append((url, json))
        assert json["queue"] == "release-jobs"
        if url.endswith("/publish"):
            payload.update(json["payload"])
            data = {"message_id": "msg-7"}
        elif url.endswith("/consume"):
            data = {"messages": [{"message_id": "msg-7", "payload": payload}]}
        else:
            assert json["message_id"] == "msg-7"
            data = {}

        class Response:
            status_code = 200

            def json(self):
                return {"ok": True, "data": data}

        return Response()

    monkeypatch.setattr("queue_worker.requests.post", post)
    client = InfraiClient(queue="release-jobs", api_key="test")
    publish_build(client, job)
    assert process_once(client, lambda received: received == job) == diagnostic_for(job, True)
    assert [url.rsplit("/", 1)[-1] for url, _ in calls] == ["publish", "consume", "ack"]
