from datetime import date, timedelta


def body(**changes):
    today = date.today()
    claim = {
        "policy_id": "POL-IN-1000",
        "member_name": "Riya Sharma",
        "treatment_type": "Hernia repair (mesh)",
        "diagnosis": "Inguinal hernia",
        "procedures": ["Mesh hernioplasty"],
        "doctor": "Dr. Test",
        "admission_date": (today - timedelta(days=5)).isoformat(),
        "discharge_date": (today - timedelta(days=4)).isoformat(),
        "amount": 85_000,
        "doctor_fee": 12_000,
    }
    return {**claim, **changes}


def submit(client, auth, **changes):
    return client.post("/api/claims", headers=auth("hospital"), json=body(**changes))


def test_sign_in_is_required(client):
    assert client.get("/api/claims").status_code == 401


def test_wrong_password_is_refused(client):
    response = client.post(
        "/api/auth/login", json={"email": "auditor@healthbridge.in", "password": "nope-nope"}
    )
    assert response.status_code == 401


def test_sample_claims_are_mostly_normal(client, auth):
    claims = client.get("/api/claims", headers=auth("admin")).json()
    high = [c for c in claims if c["riskLevel"] == "high"]
    assert len(claims) >= 20 and len(high) == 4


def test_hospital_sees_only_its_own_claims(client, auth):
    claims = client.get("/api/claims", headers=auth("hospital")).json()
    assert claims and {c["hospitalId"] for c in claims} == {"HSP-001"}
    assert client.get("/api/policy-holders", headers=auth("hospital")).status_code == 403


def test_bad_claims_are_refused(client, auth):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert submit(client, auth, discharge_date=tomorrow).status_code == 422
    assert submit(client, auth, doctor_fee=90_000).status_code == 422
    assert submit(client, auth, amount=5_000_000).status_code == 422


def test_claim_journey(client, auth):
    """Submit, refuse a duplicate, request documents, upload, verify, approve."""
    created = submit(client, auth)
    assert created.status_code == 201 or created.status_code == 200, created.text
    claim_id = created.json()["id"]
    assert submit(client, auth).status_code in (409, 422)

    def set_status(who, status):
        return client.patch(
            f"/api/claims/{claim_id}/status", headers=auth(who), json={"status": status}
        )

    assert set_status("hospital", "approved").status_code == 403
    assert set_status("reviewer", "documents_requested").status_code == 200
    notices = client.get("/api/notifications", headers=auth("hospital")).json()
    assert any(claim_id in n["body"] for n in notices)

    uploaded = client.post(
        f"/api/documents/claim/{claim_id}",
        headers=auth("hospital"),
        files={"file": ("bill.pdf", b"%PDF-1.4 test", "application/pdf")},
    )
    assert uploaded.status_code == 200
    doc_id = uploaded.json()["id"]
    assert client.patch(f"/api/documents/{doc_id}/verify", headers=auth("reviewer")).status_code == 200
    assert set_status("reviewer", "approved").status_code == 200

    review = client.get(f"/api/claims/{claim_id}/review", headers=auth("reviewer")).json()
    actions = [entry["action"] for entry in review["history"]]
    assert actions[0] == "Claim submitted" and "Approved" in actions


def test_nobody_approves_their_own_claim(client, auth):
    created = client.post(
        "/api/claims",
        headers=auth("admin"),
        json=body(
            policy_id="POL-IN-1005",
            member_name="Rahul Desai",
            hospital_id="HSP-001",
        ),
    )
    assert created.status_code in (200, 201), created.text
    response = client.patch(
        f"/api/claims/{created.json()['id']}/status",
        headers=auth("admin"),
        json={"status": "approved"},
    )
    assert response.status_code in (403, 409, 422)
