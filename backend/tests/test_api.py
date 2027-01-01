from fastapi.testclient import TestClient

from app import main

app = main.app


def test_health_and_openapi():
    client = TestClient(app)
    assert client.get("/api/v1/health").json() == {"status": "ok", "service": "the-sweep"}
    schema = client.get("/openapi.json").json()
    assert "/api/v1/files/upload" in schema["paths"]
    assert "/api/v1/jobs/{job_id}/download" in schema["paths"]
    assert "/api/v1/auth/google" not in schema["paths"]

    for origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
        response = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


def test_upload_analyze_clean_preview_report_download(tmp_path, monkeypatch):
    from app.services import registry

    settings = main.settings
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "processed_dir", tmp_path / "processed")
    monkeypatch.setattr(settings, "report_dir", tmp_path / "reports")
    for path in (settings.upload_dir, settings.processed_dir, settings.report_dir): path.mkdir(parents=True, exist_ok=True)
    registry.files.clear(); registry.jobs.clear()
    client = TestClient(app)
    upload = client.post("/api/v1/files/upload", files={"file": ("Names.csv", b"Full Name,Score\n Alice ,1\nAlice,1\n,\n", "text/csv")})
    assert upload.status_code == 200
    file_id = upload.json()["file_id"]
    proposal = upload.json()
    assert proposal["status"] == "awaiting_consent"
    assert proposal["cleaning_plan"]["requires_consent"] is True
    assert proposal["analysis"]["data_quality"]["completeness_percent"] < 100
    assert any(chart["id"] == "missing-values" for chart in proposal["analysis"]["visualizations"])
    assert "data_quality" in proposal["analysis"]
    assert client.post(f"/api/v1/files/{file_id}/clean", json={"consent": False}).status_code == 403
    assert client.get(f"/api/v1/files/{file_id}/preview", params={"cleaned": "true"}).status_code == 404
    assert client.get(f"/api/v1/files/{file_id}/analysis").json()["file_id"] == file_id
    assert client.post(f"/api/v1/files/{file_id}/analyze").json()["rows"] == 3
    cleaned = client.post(f"/api/v1/files/{file_id}/clean", json={"consent": True})
    assert cleaned.status_code == 200
    assert cleaned.json()["report"]["changes"]["rows_removed"] == 1
    assert cleaned.json()["report"]["changes"]["duplicates_removed"] == 1
    assert cleaned.json()["report"]["changes"]["audit_events_total"] > 0
    assert cleaned.json()["report"]["algorithm_guidance"]["status"] == "target_required"
    job_id = cleaned.json()["job_id"]
    assert client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "completed"
    assert client.get(f"/api/v1/jobs/{job_id}/report").status_code == 200
    diff = client.get(f"/api/v1/jobs/{job_id}/preview").json()
    assert diff["comparison_rows"][0]["changed_cells"][0]["before"] == " Alice "
    assert diff["comparison_rows"][0]["changed_cells"][0]["after"] == "Alice"
    assert client.get(f"/api/v1/files/{file_id}/preview", params={"cleaned": "true"}).json()["total_rows"] == 1
    assert client.get(f"/api/v1/jobs/{job_id}/download").status_code == 200
    assert client.get(f"/api/v1/jobs/{job_id}/report/download").status_code == 200
    assert (settings.upload_dir / f"{file_id}.csv").read_bytes() == b"Full Name,Score\n Alice ,1\nAlice,1\n,\n"


def test_reject_invalid_extension():
    response = TestClient(app).post("/api/v1/files/upload", files={"file": ("input.txt", b"a,b", "text/plain")})
    assert response.status_code == 400
    assert response.json()["detail"]["error"]["code"] == "INVALID_FILE_TYPE"


def test_logout_clears_refresh_cookie():
    response = TestClient(app).post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert "refresh_token=" in response.headers["set-cookie"]
    assert "max-age=0" in response.headers["set-cookie"].lower()


def test_clean_only_mode_reports_missing_values_fixed(tmp_path, monkeypatch):
    from app.services import registry

    settings = main.settings
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "processed_dir", tmp_path / "processed")
    monkeypatch.setattr(settings, "report_dir", tmp_path / "reports")
    for path in (settings.upload_dir, settings.processed_dir, settings.report_dir): path.mkdir(parents=True, exist_ok=True)
    registry.files.clear(); registry.jobs.clear()
    client = TestClient(app)
    response = client.post("/api/v1/files/upload", files={"file": ("missing.csv", b"Amount,Group,Empty\n1,A,\n, A ,\n2,,\n", "text/csv")}, data={"mode": "clean_only"})
    assert response.status_code == 200, response.text
    assert response.json()["mode"] == "clean_only"
    assert "visualizations" not in response.json()["analysis"]
    assert response.json()["status"] == "awaiting_consent"
    cleaned = client.post(f"/api/v1/files/{response.json()['file_id']}/clean", json={"consent": True})
    assert cleaned.status_code == 200, cleaned.text
    report = cleaned.json()["report"]
    assert report["cleaning_summary"]["fixed_by_column"]["amount"]["strategy"] == "median"
    assert report["cleaning_summary"]["fixed_by_column"]["group"]["strategy"] == "mode"
    assert report["cleaning_summary"]["fixed_by_column"]["amount"]["fill_value"] == 1.5
    assert report["cleaning_summary"]["columns_removed"] == 1
    assert report["after"]["columns"] == 2


def test_analysis_only_mode_never_cleans(tmp_path, monkeypatch):
    from app.services import registry

    settings = main.settings
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "processed_dir", tmp_path / "processed")
    monkeypatch.setattr(settings, "report_dir", tmp_path / "reports")
    for path in (settings.upload_dir, settings.processed_dir, settings.report_dir): path.mkdir(parents=True, exist_ok=True)
    registry.files.clear(); registry.jobs.clear()
    client = TestClient(app)
    response = client.post("/api/v1/files/upload", files={"file": ("analysis.csv", b"x,y\n1,2\n2,3\n", "text/csv")}, data={"mode": "analysis_only"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "analyzed"
    assert body["cleaning_plan"] is None
    assert body["analysis"]["visualizations"]
    assert client.post(f"/api/v1/files/{body['file_id']}/clean", json={"consent": True}).status_code == 409
    plan = client.post(f"/api/v1/files/{body['file_id']}/model-plan", json={"target_column": "y", "feature_columns": ["x"]})
    assert plan.status_code == 200
    assert plan.json()["target"]["role"] == "dependent variable (Y)"
    assert plan.json()["features"][0]["role"] == "independent variable (X)"
    assert plan.json()["model_trained"] is False


def test_approved_numeric_conversion_happens_before_median_fill(tmp_path, monkeypatch):
    from app.services import registry

    settings = main.settings
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "processed_dir", tmp_path / "processed")
    monkeypatch.setattr(settings, "report_dir", tmp_path / "reports")
    for path in (settings.upload_dir, settings.processed_dir, settings.report_dir): path.mkdir(parents=True, exist_ok=True)
    registry.files.clear(); registry.jobs.clear()
    client = TestClient(app)
    uploaded = client.post("/api/v1/files/upload", files={"file": ("money.csv", b"Amount USD,Group\n$10,A\n$20,B\nNA,C\n", "text/csv")})
    assert uploaded.status_code == 200, uploaded.text
    candidate = uploaded.json()["cleaning_plan"]["type_conversions"]["numeric_candidates"][0]["column"]
    cleaned = client.post(f"/api/v1/files/{uploaded.json()['file_id']}/clean", json={"consent": True, "numeric_columns": [candidate]})
    assert cleaned.status_code == 200, cleaned.text
    assert cleaned.json()["report"]["changes"]["missing_values_handling"][candidate]["strategy"] == "median"
    rows = client.get(f"/api/v1/files/{uploaded.json()['file_id']}/preview", params={"cleaned": "true"}).json()["rows"]
    assert rows[2][candidate] == 15.0


def test_nonfinite_numeric_data_does_not_break_json_or_charts(tmp_path, monkeypatch):
    from app.services import registry

    settings = main.settings
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "processed_dir", tmp_path / "processed")
    monkeypatch.setattr(settings, "report_dir", tmp_path / "reports")
    for path in (settings.upload_dir, settings.processed_dir, settings.report_dir): path.mkdir(parents=True, exist_ok=True)
    registry.files.clear(); registry.jobs.clear()
    response = TestClient(app).post("/api/v1/files/upload", files={"file": ("infinite.csv", b"value\n1\ninf\n-inf\n", "text/csv")}, data={"mode": "analysis_only"})
    assert response.status_code == 200, response.text
    stats = response.json()["analysis"]["numeric_statistics"]["value"]
    assert stats["min"] == 1.0
    assert stats["max"] == 1.0
    assert stats["non_finite_count"] == 2
    assert response.json()["analysis"]["visualizations"]
