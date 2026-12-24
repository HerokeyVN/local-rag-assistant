"""The most important tests in the project: permission isolation."""

from tests.conftest import login


def ask(client, headers, question):
    response = client.post("/api/chat", headers=headers,
                           json={"question": question})
    assert response.status_code == 200, response.text
    return response.json()


def test_health(client):
    data = client.get("/api/health").json()
    assert data["status"] == "ok"
    assert data["chunks"] > 0


def test_login_rejects_wrong_password(client):
    response = client.post("/api/auth/login",
                           json={"username": "hr.user", "password": "nope"})
    assert response.status_code == 401


def test_chat_requires_token(client):
    assert client.post("/api/chat", json={"question": "hi"}).status_code == 401


def test_hr_user_gets_cited_answer_from_hr_documents(client):
    headers = login(client, "hr.user", "hr12345")
    data = ask(client, headers, "Nhân viên được nghỉ phép năm bao nhiêu ngày?")
    assert data["refused"] is False
    assert "12" in data["answer"]
    assert any(c["filename"] == "chinh-sach-nhan-su.md" for c in data["citations"])
    assert all(c["filename"] != "kien-truc-he-thong.md" for c in data["citations"])


def test_hr_user_cannot_retrieve_engineering_documents(client):
    headers = login(client, "hr.user", "hr12345")
    data = ask(client, headers,
               "Đội trực phản hồi sự cố P1 trong bao nhiêu phút, khóa API xoay vòng thế nào?")
    cited = [c["filename"] for c in data["citations"]]
    assert "quy-trinh-phat-trien.md" not in cited
    assert "kien-truc-he-thong.md" not in cited
    assert data["refused"] is True


def test_engineering_user_cannot_retrieve_hr_documents(client):
    headers = login(client, "eng.user", "eng12345")
    data = ask(client, headers,
               "Nhân viên nghỉ phép năm bao nhiêu ngày, phụ cấp ăn trưa bao nhiêu?")
    cited = [c["filename"] for c in data["citations"]]
    assert "chinh-sach-nhan-su.md" not in cited
    assert "quy-trinh-tuyen-dung.md" not in cited
    assert data["refused"] is True


def test_admin_can_retrieve_every_department(client):
    headers = login(client, "admin", "admin123")
    data = ask(client, headers, "Sự cố P1 đội trực phản hồi trong bao nhiêu phút?")
    assert data["refused"] is False
    assert any(c["filename"] == "quy-trinh-phat-trien.md" for c in data["citations"])


def test_out_of_scope_question_is_refused_not_invented(client):
    headers = login(client, "hr.user", "hr12345")
    data = ask(client, headers, "Giá vé máy bay đi Đà Nẵng tuần sau là bao nhiêu?")
    assert data["refused"] is True
    assert data["citations"] == []


def test_document_list_is_filtered_by_department(client):
    headers = login(client, "hr.user", "hr12345")
    documents = client.get("/api/documents", headers=headers).json()
    assert documents
    assert all(doc["department"] == "hr" for doc in documents)


def test_upload_to_foreign_department_is_forbidden(client):
    headers = login(client, "hr.user", "hr12345")
    response = client.post(
        "/api/documents", headers=headers,
        data={"department": "engineering"},
        files={"file": ("note.md", b"# Note\n\nHello world content here.")},
    )
    assert response.status_code == 403


def test_upload_then_ask_roundtrip(client):
    headers = login(client, "eng.user", "eng12345")
    response = client.post(
        "/api/documents", headers=headers,
        data={"department": "engineering"},
        files={"file": ("runbook.md",
                        "# Runbook\n\n## Khởi động lại dịch vụ thanh toán\n"
                        "Để khởi động lại dịch vụ thanh toán, chạy lệnh restart-payment "
                        "rồi kiểm tra hàng đợi giao dịch trong 5 phút.".encode())},
    )
    assert response.status_code == 200, response.text
    data = ask(client, headers, "Khởi động lại dịch vụ thanh toán bằng lệnh gì?")
    assert data["refused"] is False
    assert any(c["filename"] == "runbook.md" for c in data["citations"])
