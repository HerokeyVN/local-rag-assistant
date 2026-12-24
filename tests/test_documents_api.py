"""Document listing and deletion must respect department permission."""

from tests.conftest import login


def upload(client, headers, department, filename, text):
    response = client.post(
        "/api/documents",
        headers=headers,
        data={"department": department},
        files={"file": (filename, text.encode("utf-8"), "text/markdown")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_list_documents_is_scoped_by_department(client):
    hr_headers = login(client, "hr.user", "hr12345")
    response = client.get("/api/documents", headers=hr_headers)
    assert response.status_code == 200
    documents = response.json()
    assert documents
    assert all(document["department"] == "hr" for document in documents)


def test_user_can_delete_own_department_document(client):
    hr_headers = login(client, "hr.user", "hr12345")
    document = upload(
        client, hr_headers, "hr", "tam-thoi.md",
        "# Tạm thời\n\nTài liệu tạm để kiểm tra xóa.",
    )

    response = client.delete(
        f"/api/documents/{document['id']}", headers=hr_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] is True

    remaining = client.get("/api/documents", headers=hr_headers).json()
    assert document["id"] not in {item["id"] for item in remaining}


def test_user_cannot_delete_other_department_document(client):
    admin_headers = login(client, "admin", "admin123")
    hr_headers = login(client, "hr.user", "hr12345")

    all_documents = client.get(
        "/api/documents", headers=admin_headers
    ).json()
    engineering = next(
        item for item in all_documents
        if item["department"] == "engineering"
    )

    response = client.delete(
        f"/api/documents/{engineering['id']}", headers=hr_headers
    )
    assert response.status_code == 403

    remaining = client.get(
        "/api/documents", headers=admin_headers
    ).json()
    assert engineering["id"] in {item["id"] for item in remaining}


def test_admin_can_delete_any_document_and_missing_is_404(client):
    admin_headers = login(client, "admin", "admin123")
    document = upload(
        client, admin_headers, "engineering", "tam-ky-thuat.md",
        "# Tạm\n\nTài liệu kỹ thuật tạm để kiểm tra xóa.",
    )

    response = client.delete(
        f"/api/documents/{document['id']}", headers=admin_headers
    )
    assert response.status_code == 200

    missing = client.delete(
        "/api/documents/00000000-0000-0000-0000-000000000000",
        headers=admin_headers,
    )
    assert missing.status_code == 404
