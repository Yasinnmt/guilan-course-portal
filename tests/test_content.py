"""Course content security tests: URL sanitization, magic-byte check, and private download auth."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

from courseapplication.exceptions import AuthorizationError, ValidationError
from courseapplication.models import CONTENT_FILE, CONTENT_VIDEO
from courseapplication.services import content_service
from tests.conftest import login


def test_unsafe_video_urls_rejected():
    for bad in ("javascript:alert(1)", "data:text/html,<script>alert(1)</script>", "ftp://example.com/v"):
        with pytest.raises(ValidationError):
            content_service.validate_video_url(bad)

    assert content_service.to_embed_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == (
        "https://www.youtube.com/embed/dQw4w9WgXcQ"
    )
    assert content_service.to_embed_url("https://www.aparat.com/v/abc123") == (
        "https://www.aparat.com/video/video/embed/videohash/abc123/vt/frame"
    )


def test_spoofed_pdf_magic_bytes_rejected(app, seeded_data):
    """A text/HTML payload renamed to .pdf must fail magic-byte inspection."""
    with app.app_context():
        fake_pdf = FileStorage(
            stream=io.BytesIO(b"<html>not a real pdf</html>"),
            filename="malicious.pdf",
            content_type="application/pdf",
        )
        with pytest.raises(ValidationError) as exc_info:
            content_service.create_content(
                course_id=seeded_data["cs101"].id,
                actor=seeded_data["inst1"],
                title="Fake PDF",
                content_type=CONTENT_FILE,
                file_storage=fake_pdf,
            )
        assert exc_info.value.message_key == "errors.invalid_file_signature"


def test_valid_pdf_upload_authorized_download_and_cleanup(client, app, seeded_data):
    """Uploaded PDF is accessible to enrolled/passed student, blocked for unenrolled student, and deleted from disk."""
    with app.app_context():
        real_pdf = FileStorage(
            stream=io.BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"),
            filename="lecture01.pdf",
            content_type="application/pdf",
        )
        content = content_service.create_content(
            course_id=seeded_data["cs101"].id,
            actor=seeded_data["inst1"],
            title="Lecture 1 Slides",
            content_type=CONTENT_FILE,
            file_storage=real_pdf,
        )
        content_id = content.id
        stored_path = Path(app.config["UPLOAD_FOLDER"]) / content.file_path
        assert stored_path.is_file()

    # Unenrolled student (Sara) is denied
    login(client, "sara@guilan.ac.ir", "Student@1234")
    assert client.get(f"/content/{content_id}/download").status_code == 403
    client.post("/logout")

    # Passed student (Yasin) downloads successfully as attachment
    login(client, "yasin@guilan.ac.ir", "Student@1234")
    with client.get(f"/content/{content_id}/download") as dl_resp:
        assert dl_resp.status_code == 200
        assert dl_resp.data.startswith(b"%PDF-1.4")
        assert "attachment" in dl_resp.headers.get("Content-Disposition", "")

    # Another instructor cannot delete inst1's content
    with app.app_context():
        with pytest.raises(AuthorizationError):
            content_service.delete_content(content_id, actor=seeded_data["inst2"])

        # Owner deletes content and physical file is removed
        content_service.delete_content(content_id, actor=seeded_data["inst1"])
        assert not stored_path.exists()


def test_video_content_creation(app, seeded_data):
    with app.app_context():
        item = content_service.create_content(
            course_id=seeded_data["cs101"].id,
            actor=seeded_data["inst1"],
            title="Intro Video",
            content_type=CONTENT_VIDEO,
            content_body="https://youtu.be/dQw4w9WgXcQ",
        )
        assert item.content_type == CONTENT_VIDEO
