"""
Automated tests for Step 114: Clerk JWT Verification, Professional Profile Validation,
Protected Clinical Report Export Authorization, Cross-User Isolation, and In-Memory PDF Generation.
"""
import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402
from app.authentication.jwt_verifier import _get_jwk_client  # noqa: E402
from app.authentication.ownership import record_session_owner  # noqa: E402
from app.utils.nifti_utils import cleanup_session_dir  # noqa: E402


class DummySigningKey:
    def __init__(self, key):
        self.key = key


class DummyJwkClient:
    def __init__(self, public_key):
        self._public_key = public_key

    def get_signing_key_from_jwt(self, _token):
        return DummySigningKey(self._public_key)


class TestAuthProfileAndReportExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.public_key = cls.private_key.public_key()
        cls.issuer = "https://clerk.example.test"
        cls.client = TestClient(app)

    def setUp(self):
        _get_jwk_client.cache_clear()
        cleanup_session_dir("session-uuid-1111")
        cleanup_session_dir("unowned-legacy-session-9999")
        self.env_patch = patch.dict(
            os.environ,
            {
                "CLERK_SECRET_KEY": "sk_test_dummy_for_unit_tests_only",
                "CLERK_JWT_ISSUER": self.issuer,
                "CLERK_AUTHORIZED_PARTIES": "http://localhost:3000,http://127.0.0.1:3000",
            },
            clear=False,
        )
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()

    def _make_token(self, sub="user_123", azp="http://127.0.0.1:3000", iss=None, exp_offset=300):
        now = int(time.time())
        payload = {
            "sub": sub,
            "sid": "sess_abc",
            "iss": iss or self.issuer,
            "iat": now - 10,
            "nbf": now - 10,
            "exp": now + exp_offset,
            "azp": azp,
        }
        return jwt.encode(payload, self.private_key, algorithm="RS256")

    def _clerk_user_record(self, user_id="user_123", complete=True):
        meta = {}
        if complete:
            meta["clinical_profile"] = {
                "full_name": "Rahul Nag",
                "institution_name": "Neuro Research Lab",
                "institution_location": "Bengaluru, India",
                "specialization": "Medical AI",
                "designation": "Independent Researcher",
                "self_reported": True,
            }
        return {
            "id": user_id,
            "first_name": "Rahul",
            "last_name": "Nag",
            "image_url": "https://img.clerk.com/avatar.png",
            "primary_email_address_id": "idn_1",
            "email_addresses": [
                {
                    "id": "idn_1",
                    "email_address": "rahul@example.com",
                    "verification": {"status": "verified"},
                }
            ],
            "public_metadata": meta,
        }

    def test_public_auth_status_and_unauthenticated_rejection(self):
        r_status = self.client.get("/api/auth/status")
        self.assertEqual(r_status.status_code, 200)
        self.assertFalse(r_status.json()["auth_required_for_ai_tools"])

        # Direct unauthenticated requests to profile & protected report export must fail closed (401)
        self.assertEqual(self.client.get("/api/profile/me").status_code, 401)
        payload = {
            "patient_id": "BraTS2021_01017",
            "seg_source": "ground_truth",
            "modality": "flair",
            "patient_details": {
                "patient_name": "Test Patient",
                "patient_age": 45,
                "patient_gender": "Female",
            },
        }
        self.assertEqual(self.client.post("/api/reports/export/authorize-print", json=payload).status_code, 401)
        self.assertEqual(self.client.post("/api/reports/export/pdf", json=payload).status_code, 401)

    def test_expired_tampered_and_unauthorized_azp_tokens_rejected(self):
        with patch("app.authentication.jwt_verifier._get_jwk_client", return_value=DummyJwkClient(self.public_key)):
            expired = self._make_token(exp_offset=-60)
            self.assertEqual(
                self.client.get("/api/profile/me", headers={"Authorization": f"Bearer {expired}"}).status_code,
                401,
            )

            bad_azp = self._make_token(azp="https://evil.example.com")
            self.assertEqual(
                self.client.get("/api/profile/me", headers={"Authorization": f"Bearer {bad_azp}"}).status_code,
                401,
            )

            valid = self._make_token()
            tampered = valid[:-4] + "AAAA"
            self.assertEqual(
                self.client.get("/api/profile/me", headers={"Authorization": f"Bearer {tampered}"}).status_code,
                401,
            )

    def test_incomplete_profile_rejected_on_export(self):
        token = self._make_token()
        with patch("app.authentication.jwt_verifier._get_jwk_client", return_value=DummyJwkClient(self.public_key)), \
             patch("app.authentication.dependencies.fetch_clerk_user_record", return_value=self._clerk_user_record(complete=False)):
            payload = {
                "patient_id": "BraTS2021_01017",
                "seg_source": "ground_truth",
                "modality": "flair",
                "patient_details": {
                    "patient_name": "Synthetic Case",
                    "patient_age": 52,
                    "patient_gender": "Other",
                },
            }
            resp = self.client.post(
                "/api/reports/export/pdf",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(resp.status_code, 403)
            self.assertIn("Professional profile must be completed", resp.json()["detail"])

    def test_authorized_pdf_export_print_sanitization_and_cross_user_isolation(self):
        token_u1 = self._make_token(sub="user_1")
        token_u2 = self._make_token(sub="user_2")

        fake_burden = {
            "success": True,
            "whole_tumor": {"volume_cm3": 54.538, "voxel_count": 54538},
            "tumor_core": {"volume_cm3": 9.245, "voxel_count": 9245},
            "enhancing_tumor": {"volume_cm3": 7.134, "voxel_count": 7134},
            "subcomponents": {
                "edema": {"volume_cm3": 45.293, "voxel_count": 45293},
                "necrotic_core": {"volume_cm3": 2.111, "voxel_count": 2111},
            },
            "relative_tumor_burden": {"relative_burden_percentage": 4.12},
            "burden_category": {"label": "Moderate"},
        }

        with patch("app.authentication.jwt_verifier._get_jwk_client", return_value=DummyJwkClient(self.public_key)), \
             patch("app.authentication.dependencies.fetch_clerk_user_record", side_effect=lambda uid: self._clerk_user_record(user_id=uid, complete=True)), \
             patch("app.clinical_report_export.routes.TumorBurdenService.analyze_tumor_burden", return_value=fake_burden):

            # Establish persistent session ownership at session creation time
            record_session_owner("session-uuid-1111", "user_1", source_type="upload")

            # 1. Authorized PDF export with Unicode + HTML injection attempt stripped cleanly
            payload = {
                "patient_id": "session-uuid-1111",
                "seg_source": "prediction",
                "modality": "flair",
                "patient_details": {
                    "patient_name": "José <script>alert(1)</script> García",
                    "patient_age": 61,
                    "patient_gender": "Male",
                },
            }
            r_pdf = self.client.post(
                "/api/reports/export/pdf",
                json=payload,
                headers={"Authorization": f"Bearer {token_u1}"},
            )
            self.assertEqual(r_pdf.status_code, 200)
            self.assertEqual(r_pdf.headers["content-type"], "application/pdf")
            self.assertIn("no-store", r_pdf.headers["cache-control"])
            self.assertTrue(r_pdf.content.startswith(b"%PDF-"))

            # 2. Authorized Print returns sanitized patient name without <script>
            r_prt = self.client.post(
                "/api/reports/export/authorize-print",
                json=payload,
                headers={"Authorization": f"Bearer {token_u1}"},
            )
            self.assertEqual(r_prt.status_code, 200)
            self.assertEqual(r_prt.json()["patient_details"]["patient_name"], "José alert(1) García")

            # 3. Cross-user isolation: user_2 cannot export user_1's live session
            r_cross = self.client.post(
                "/api/reports/export/pdf",
                json=payload,
                headers={"Authorization": f"Bearer {token_u2}"},
            )
            self.assertEqual(r_cross.status_code, 403)

            # 4. Legacy/unowned session cannot be claimed first-come-first-served
            unowned_payload = dict(payload, patient_id="unowned-legacy-session-9999")
            r_unowned = self.client.post(
                "/api/reports/export/pdf",
                json=unowned_payload,
                headers={"Authorization": f"Bearer {token_u2}"},
            )
            self.assertEqual(r_unowned.status_code, 403)

    def test_authenticated_get_and_put_doctor_hospital_profile_and_logo(self):
        import io
        from PIL import Image

        token = self._make_token(sub="user_doc_1")
        user_rec = self._clerk_user_record(user_id="user_doc_1", complete=False)

        class FakeHttpxResponse:
            def __init__(self, status_code, data):
                self.status_code = status_code
                self._data = data
            def json(self):
                return self._data

        def fake_patch(url, headers=None, json=None, timeout=10.0):
            updated = dict(user_rec)
            updated["public_metadata"] = json["public_metadata"]
            return FakeHttpxResponse(200, updated)

        with patch("app.authentication.jwt_verifier._get_jwk_client", return_value=DummyJwkClient(self.public_key)), \
             patch("app.authentication.dependencies.fetch_clerk_user_record", return_value=user_rec), \
             patch("app.profile.service.httpx.patch", side_effect=fake_patch):

            # GET /api/profile/me works with valid Bearer token
            r_get = self.client.get("/api/profile/me", headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(r_get.status_code, 200)
            self.assertFalse(r_get.json()["is_complete"])

            # PUT /api/profile/me updates Doctor & Hospital Profile
            put_payload = {
                "title": "Dr.",
                "full_name": "Ananya Rao",
                "role": "Radiologist",
                "designation": "Senior Neuroradiologist",
                "specialization": "Neuro-Oncology Imaging",
                "department": "Department of Neuroradiology",
                "qualifications": "MBBS, MD, DM",
                "years_of_experience": 11,
                "medical_registration_number": "KMC-98765",
                "institution_name": "City Neurosciences Hospital",
                "institution_type": "Private Hospital",
                "institution_address": "12 MG Road",
                "city": "Bengaluru",
                "state": "Karnataka",
                "country": "India",
                "postal_code": "560001",
                "institution_location": "Bengaluru, Karnataka, India",
                "official_website": "https://cityneuro.example.org",
            }
            r_put = self.client.put("/api/profile/me", json=put_payload, headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(r_put.status_code, 200)
            body = r_put.json()
            self.assertTrue(body["is_complete"])
            self.assertEqual(body["completion_percent"], 100)
            self.assertEqual(body["display_name"], "Dr. Ananya Rao")
            self.assertEqual(body["role"], "Radiologist")
            self.assertEqual(body["institution_type"], "Private Hospital")

            # Hospital Logo upload -> get -> delete
            buf = io.BytesIO()
            Image.new("RGB", (64, 64), color=(16, 59, 92)).save(buf, format="PNG")
            buf.seek(0)
            r_up = self.client.post(
                "/api/profile/hospital-logo",
                files={"file": ("logo.png", buf.getvalue(), "image/png")},
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(r_up.status_code, 200)
            self.assertTrue(r_up.json()["has_hospital_logo"])

            r_logo = self.client.get("/api/profile/hospital-logo", headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(r_logo.status_code, 200)
            self.assertEqual(r_logo.headers["content-type"], "image/png")

            r_del = self.client.delete("/api/profile/hospital-logo", headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(r_del.status_code, 200)
            self.assertFalse(r_del.json()["has_hospital_logo"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
