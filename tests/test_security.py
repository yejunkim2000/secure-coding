"""Security-focused tests: these encode the fixes for each identified weakness."""
from app.extensions import db
from app.models import User, Product
from tests.conftest import login


def test_password_is_hashed_not_plaintext(app, make_user):
    make_user(username="bob", password="Password123")
    with app.app_context():
        u = db.session.query(User).filter_by(username="bob").first()
        assert u.password_hash != "Password123"
        assert u.check_password("Password123")
        assert not u.check_password("wrong")


def test_weak_password_rejected(client):
    r = client.post(
        "/register",
        data={"username": "weakling", "password": "short", "confirm": "short"},
        follow_redirects=True,
    )
    # Registration form validation blocks passwords under 10 chars.
    with client.application.app_context():
        assert db.session.query(User).filter_by(username="weakling").first() is None


def test_login_required_redirect(client):
    r = client.get("/dashboard")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_security_headers_present(client):
    r = client.get("/login")
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert "Content-Security-Policy" in r.headers


def test_idor_cannot_edit_others_product(app, client, make_user):
    owner = make_user(username="owner", password="Password123")
    make_user(username="attacker", password="Password123")
    with app.app_context():
        p = Product(title="t", description="d", price=100, seller_id=owner)
        db.session.add(p)
        db.session.commit()
        pid = p.id

    login(client, "attacker", "Password123")
    r = client.get(f"/product/{pid}/edit")
    assert r.status_code == 403  # ownership enforced

    r = client.post(
        f"/product/{pid}/delete",
        data={"csrf_token": "x"},
        follow_redirects=False,
    )
    # deletion also blocked (403) for non-owner
    assert r.status_code == 403


def test_admin_route_requires_admin(app, client, make_user):
    make_user(username="normal", password="Password123")
    login(client, "normal", "Password123")
    r = client.get("/admin/")
    assert r.status_code == 403


def test_admin_route_allows_admin(app, client, make_user):
    make_user(username="root", password="Password123", admin=True)
    login(client, "root", "Password123")
    r = client.get("/admin/")
    assert r.status_code == 200


def test_transfer_rejects_insufficient_balance(app, client, make_user):
    make_user(username="poor", password="Password123", balance=100)
    make_user(username="rich", password="Password123", balance=0)
    login(client, "poor", "Password123")
    client.post(
        "/wallet/transfer",
        data={"to_username": "rich", "amount": "5000", "memo": ""},
        follow_redirects=True,
    )
    with app.app_context():
        poor = db.session.query(User).filter_by(username="poor").first()
        rich = db.session.query(User).filter_by(username="rich").first()
        assert poor.balance == 100  # unchanged
        assert rich.balance == 0


def test_transfer_moves_money(app, client, make_user):
    make_user(username="sender", password="Password123", balance=1000)
    make_user(username="receiver", password="Password123", balance=0)
    login(client, "sender", "Password123")
    client.post(
        "/wallet/transfer",
        data={"to_username": "receiver", "amount": "700", "memo": "hi"},
        follow_redirects=True,
    )
    with app.app_context():
        s = db.session.query(User).filter_by(username="sender").first()
        r = db.session.query(User).filter_by(username="receiver").first()
        assert s.balance == 300
        assert r.balance == 700


def test_cannot_transfer_to_self(app, client, make_user):
    make_user(username="solo", password="Password123", balance=1000)
    login(client, "solo", "Password123")
    client.post(
        "/wallet/transfer",
        data={"to_username": "solo", "amount": "100", "memo": ""},
        follow_redirects=True,
    )
    with app.app_context():
        u = db.session.query(User).filter_by(username="solo").first()
        assert u.balance == 1000  # unchanged


def test_stored_xss_is_neutralized_in_bio(app, client, make_user):
    make_user(username="xss", password="Password123")
    login(client, "xss", "Password123")
    client.post(
        "/mypage/profile",
        data={"bio": "<script>alert(1)</script>hello"},
        follow_redirects=True,
    )
    with app.app_context():
        u = db.session.query(User).filter_by(username="xss").first()
        assert "<script>" not in u.bio
        assert "hello" in u.bio


def test_report_threshold_blocks_product(app, client, make_user):
    seller = make_user(username="seller", password="Password123")
    with app.app_context():
        p = Product(title="bad", description="d", price=1, seller_id=seller)
        db.session.add(p)
        db.session.commit()
        pid = p.id

    # three distinct reporters trigger the block threshold (default 3)
    for i in range(3):
        make_user(username=f"rep{i}", password="Password123")
        login(client, f"rep{i}", "Password123")
        client.post(
            "/report",
            data={"target_type": "product", "target_id": pid, "reason": "scam listing"},
            follow_redirects=True,
        )
        client.get("/logout")

    with app.app_context():
        p = db.session.get(Product, pid)
        assert p.is_blocked is True


def test_duplicate_report_blocked(app, client, make_user):
    seller = make_user(username="s2", password="Password123")
    reporter = make_user(username="r2", password="Password123")
    with app.app_context():
        p = Product(title="x", description="d", price=1, seller_id=seller)
        db.session.add(p)
        db.session.commit()
        pid = p.id
    login(client, "r2", "Password123")
    for _ in range(2):
        client.post(
            "/report",
            data={"target_type": "product", "target_id": pid, "reason": "reason text"},
            follow_redirects=True,
        )
    with app.app_context():
        from app.models import Report
        count = db.session.query(Report).filter_by(target_id=pid).count()
        assert count == 1  # second report rejected by unique constraint check


def test_disguised_nonimage_upload_rejected(app, client, make_user):
    import io
    make_user(username="uploader", password="Password123")
    login(client, "uploader", "Password123")
    # A text file renamed to .png — magic-byte sniffing must reject it.
    fake = (io.BytesIO(b"#!/bin/sh\nrm -rf /\n"), "evil.png")
    r = client.post(
        "/product/new",
        data={"title": "t", "description": "d", "price": "10", "image": fake},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    with app.app_context():
        assert db.session.query(Product).filter_by(title="t").first() is None


def test_valid_png_upload_accepted(app, client, make_user):
    import io
    make_user(username="uploader2", password="Password123")
    login(client, "uploader2", "Password123")
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
        "890000000a49444154789c6360000002000154a24f5f0000000049454e44ae426082"
    )
    img = (io.BytesIO(png), "real.png")
    r = client.post(
        "/product/new",
        data={"title": "realprod", "description": "d", "price": "10", "image": img},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    with app.app_context():
        p = db.session.query(Product).filter_by(title="realprod").first()
        assert p is not None
        assert p.image_filename and p.image_filename.endswith(".png")


def test_open_redirect_blocked(app, client, make_user):
    make_user(username="redir", password="Password123")
    r = client.post(
        "/login?next=https://evil.example/",
        data={"username": "redir", "password": "Password123"},
        follow_redirects=False,
    )
    # Should never redirect to an external host.
    assert "evil.example" not in r.headers.get("Location", "")
