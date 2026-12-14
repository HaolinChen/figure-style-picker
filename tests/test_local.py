from fastapi.testclient import TestClient
from backend.api import create_app
from backend.projects import init_project
from backend.workspace import BASE


def test_open_prints_terminal_reminder_before_serving(monkeypatch, capsys):
    from types import SimpleNamespace
    import uvicorn
    from backend import cli

    def check_output(self, sockets):
        url = f"http://127.0.0.1:{sockets[0].getsockname()[1]}/"
        output = capsys.readouterr().out
        assert url in output
        assert "Keep this window open while editing." in output
        assert "Ctrl+C" in output

    monkeypatch.setattr(uvicorn.Server, "run", check_output)
    cli.run(SimpleNamespace(command="open", project=None, slide=None, port=0, no_browser=True))


def test_local_boundary_and_sync(tmp_path):
    root = tmp_path / "project"
    init_project(BASE / "examples", root)
    app = create_app(root)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        assert c.post("/api/load", json={}).status_code == 403
        c.headers["x-fsp"] = "1"
        assert c.post("/api/load", headers={"origin": "https://example.org"}, json={}).status_code == 403
        doc = c.post("/api/load", json={}).json()
        assert len(doc["figures"]) == 4
        data = dict(project=doc.pop("project"), data=doc)
        doc["state"] = {"global": {"preset": "indigo"}}
        assert c.post("/api/save", json=data).json()["state"] == doc["state"]
        doc["figures"][0]["sha256"] = "x"
        assert c.post("/api/save", json=data).status_code == 400
        assert c.post("/api/icon", json={"svg": "<svg><script/></svg>"}).status_code == 400


def test_sidecar_variants(tmp_path):
    folder = tmp_path / "drawings" / "diagram"
    folder.mkdir(parents=True)
    for file in ("fig.svg", "fig.final.svg", "fig.lint.svg"):
        (folder / file).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    project = init_project(folder.parent, tmp_path / "config")
    assert [f["id"] for f in project["figures"]] == ["diagram"]
