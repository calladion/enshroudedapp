import time

from fastapi.testclient import TestClient

from shroudstock.timers import Timers


def test_timers_roundtrip(tmp_path):
    t = Timers(tmp_path / "timers.json")
    assert t.state()["minutes"] == 30
    a = t.add()
    b = t.add("Ruin by the lake", 45)
    st = t.state()
    assert [x["label"] for x in st["timers"]] == ["Ruin by the lake", "Chest 1"]
    assert 44 * 60 < st["timers"][0]["remaining"] <= 45 * 60
    assert t.update(a["id"], label="Elixir well", restart=True)
    assert t.remove(b["id"]) and not t.remove(b["id"])
    t.set_default(20)
    assert t.state()["minutes"] == 20 and t.add()["minutes"] == 20


def test_timer_api(tmp_path):
    from shroudstock.server import create_app

    class FakeTracker:
        pass

    c = TestClient(create_app(FakeTracker(), Timers(tmp_path / "t.json")), client=("127.0.0.1", 50000))
    st = c.post("/api/timers", json={"label": "A", "minutes": 1}).json()
    tid = st["timers"][0]["id"]
    assert c.put(f"/api/timers/{tid}", json={"minutes": 2}).json()["timers"][0]["minutes"] == 2
    assert c.put("/api/timers/default", json={"minutes": 0}).status_code == 400
    assert c.delete(f"/api/timers/{tid}").json()["timers"] == []
    assert c.delete(f"/api/timers/{tid}").status_code == 404
