def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"ok": True}


def test_student_dashboard_requires_login(client):
    response = client.get("/student/dashboard", follow_redirects=False)
    assert response.status_code in (302, 401)


def test_sme_dashboard_requires_login(client):
    response = client.get("/sme/dashboard", follow_redirects=False)
    assert response.status_code in (302, 401)


def test_admin_dashboard_requires_login(client):
    response = client.get("/_control-panel/dashboard", follow_redirects=False)
    assert response.status_code in (302, 401, 404)
