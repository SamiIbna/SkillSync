from app.extensions import db
from app.models import Project, User


def test_public_projects_loads_on_empty_and_populated_db(client, app):
    response = client.get("/projects")
    assert response.status_code == 200
    assert b"No open projects yet." in response.data

    with app.app_context():
        sme = User(
            name="SME Owner",
            email="sme@example.com",
            role="sme",
        )
        sme.set_password("Passw0rd!")
        db.session.add(sme)
        db.session.flush()

        project = Project(
            sme_user_id=sme.id,
            title="Fresh DB Project",
            description="Public project smoke test",
            required_skills="Python, Flask",
            status="approved",
            mode="remote",
            location="Remote",
            duration="1 week",
        )
        db.session.add(project)
        db.session.commit()

    response = client.get("/projects")
    assert response.status_code == 200
    assert b"Fresh DB Project" in response.data
