"""
SQLite persistence layer for Neuro Resonence AI.
Stores:
1. account_profiles: immutable Clerk user_id -> self-reported professional & hospital profile.
2. patient_cases: case_id -> owner-isolated patient metadata with retention TTL.
Never stores passwords, raw JWTs, or secret keys.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Dict, Iterator, Optional

from app.config.storage import get_runtime_root_dir

_DB_LOCK = Lock()
PROFILE_SCHEMA_VERSION = "2.0.0"
DEFAULT_CASE_RETENTION_HOURS = 168  # 7 days


def get_database_path() -> Path:
    explicit = os.getenv("NEURO_DB_PATH", "").strip()
    if explicit:
        p = Path(explicit)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    root = get_runtime_root_dir()
    root.mkdir(parents=True, exist_ok=True)
    return root / "neuro_resonence.db"


@contextmanager
def get_db_connection() -> Iterator[sqlite3.Connection]:
    db_path = get_database_path()
    conn = sqlite3.connect(str(db_path), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Idempotent schema creation and safe migration."""
    with _DB_LOCK, get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS account_profiles (
                user_id TEXT PRIMARY KEY,
                email TEXT,
                title TEXT NOT NULL DEFAULT '',
                full_name TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT '',
                designation TEXT NOT NULL DEFAULT '',
                specialization TEXT NOT NULL DEFAULT '',
                department TEXT NOT NULL DEFAULT '',
                qualifications TEXT NOT NULL DEFAULT '',
                years_of_experience INTEGER,
                medical_registration_number TEXT NOT NULL DEFAULT '',
                institution_name TEXT NOT NULL DEFAULT '',
                institution_type TEXT NOT NULL DEFAULT '',
                institution_address TEXT NOT NULL DEFAULT '',
                city TEXT NOT NULL DEFAULT '',
                state TEXT NOT NULL DEFAULT '',
                country TEXT NOT NULL DEFAULT '',
                postal_code TEXT NOT NULL DEFAULT '',
                institution_location TEXT NOT NULL DEFAULT '',
                official_website TEXT NOT NULL DEFAULT '',
                is_complete INTEGER NOT NULL DEFAULT 0,
                schema_version TEXT NOT NULL DEFAULT '2.0.0',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS patient_cases (
                case_id TEXT PRIMARY KEY,
                owner_user_id TEXT NOT NULL,
                patient_name TEXT NOT NULL,
                patient_ref_id TEXT NOT NULL DEFAULT '',
                patient_dob TEXT NOT NULL DEFAULT '',
                patient_age INTEGER,
                patient_gender TEXT NOT NULL DEFAULT 'Not disclosed',
                exam_date TEXT NOT NULL DEFAULT '',
                clinical_indication TEXT NOT NULL DEFAULT '',
                referring_physician TEXT NOT NULL DEFAULT '',
                clinical_notes TEXT NOT NULL DEFAULT '',
                consent_acknowledged INTEGER NOT NULL DEFAULT 1,
                analysis_status TEXT NOT NULL DEFAULT 'pending',
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_patient_cases_owner ON patient_cases(owner_user_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_patient_cases_expires ON patient_cases(expires_at)"
        )
        cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(patient_cases)").fetchall()
        }
        if "patient_dob" not in cols:
            conn.execute(
                "ALTER TABLE patient_cases ADD COLUMN patient_dob TEXT NOT NULL DEFAULT ''"
            )


def get_account_profile_row(user_id: str) -> Optional[Dict[str, Any]]:
    with _DB_LOCK, get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM account_profiles WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def upsert_account_profile_row(data: Dict[str, Any]) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK, get_db_connection() as conn:
        existing = conn.execute(
            "SELECT created_at FROM account_profiles WHERE user_id = ?",
            (data["user_id"],),
        ).fetchone()
        created_at = existing["created_at"] if existing else now
        conn.execute(
            """
            INSERT INTO account_profiles (
                user_id, email, title, full_name, role, designation, specialization,
                department, qualifications, years_of_experience, medical_registration_number,
                institution_name, institution_type, institution_address, city, state,
                country, postal_code, institution_location, official_website,
                is_complete, schema_version, created_at, updated_at
            ) VALUES (
                :user_id, :email, :title, :full_name, :role, :designation, :specialization,
                :department, :qualifications, :years_of_experience, :medical_registration_number,
                :institution_name, :institution_type, :institution_address, :city, :state,
                :country, :postal_code, :institution_location, :official_website,
                :is_complete, :schema_version, :created_at, :updated_at
            )
            ON CONFLICT(user_id) DO UPDATE SET
                email = excluded.email,
                title = excluded.title,
                full_name = excluded.full_name,
                role = excluded.role,
                designation = excluded.designation,
                specialization = excluded.specialization,
                department = excluded.department,
                qualifications = excluded.qualifications,
                years_of_experience = excluded.years_of_experience,
                medical_registration_number = excluded.medical_registration_number,
                institution_name = excluded.institution_name,
                institution_type = excluded.institution_type,
                institution_address = excluded.institution_address,
                city = excluded.city,
                state = excluded.state,
                country = excluded.country,
                postal_code = excluded.postal_code,
                institution_location = excluded.institution_location,
                official_website = excluded.official_website,
                is_complete = excluded.is_complete,
                schema_version = excluded.schema_version,
                updated_at = excluded.updated_at
            """,
            {
                **data,
                "is_complete": 1 if data.get("is_complete") else 0,
                "schema_version": PROFILE_SCHEMA_VERSION,
                "created_at": created_at,
                "updated_at": now,
            },
        )
        row = conn.execute(
            "SELECT * FROM account_profiles WHERE user_id = ?", (data["user_id"],)
        ).fetchone()
        return dict(row)


def delete_account_profile_row(user_id: str) -> bool:
    with _DB_LOCK, get_db_connection() as conn:
        cur = conn.execute("DELETE FROM account_profiles WHERE user_id = ?", (user_id,))
        return cur.rowcount > 0


def upsert_patient_case_row(data: Dict[str, Any]) -> Dict[str, Any]:
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()
    retention_hours = int(os.getenv("CASE_RETENTION_HOURS", str(DEFAULT_CASE_RETENTION_HOURS)))
    expires_at = (now_dt + timedelta(hours=max(1, retention_hours))).isoformat()

    with _DB_LOCK, get_db_connection() as conn:
        existing = conn.execute(
            "SELECT owner_user_id, created_at FROM patient_cases WHERE case_id = ?",
            (data["case_id"],),
        ).fetchone()
        if existing and existing["owner_user_id"] != data["owner_user_id"]:
            raise PermissionError("Case ID is already bound to another authenticated user.")
        created_at = existing["created_at"] if existing else now

        conn.execute(
            """
            INSERT INTO patient_cases (
                case_id, owner_user_id, patient_name, patient_ref_id, patient_dob,
                patient_age, patient_gender, exam_date, clinical_indication,
                referring_physician, clinical_notes, consent_acknowledged,
                analysis_status, expires_at, created_at, updated_at
            ) VALUES (
                :case_id, :owner_user_id, :patient_name, :patient_ref_id, :patient_dob,
                :patient_age, :patient_gender, :exam_date, :clinical_indication,
                :referring_physician, :clinical_notes, :consent_acknowledged,
                :analysis_status, :expires_at, :created_at, :updated_at
            )
            ON CONFLICT(case_id) DO UPDATE SET
                patient_name = excluded.patient_name,
                patient_ref_id = excluded.patient_ref_id,
                patient_dob = excluded.patient_dob,
                patient_age = excluded.patient_age,
                patient_gender = excluded.patient_gender,
                exam_date = excluded.exam_date,
                clinical_indication = excluded.clinical_indication,
                referring_physician = excluded.referring_physician,
                clinical_notes = excluded.clinical_notes,
                consent_acknowledged = excluded.consent_acknowledged,
                analysis_status = excluded.analysis_status,
                expires_at = excluded.expires_at,
                updated_at = excluded.updated_at
            """,
            {
                "patient_dob": "",
                **data,
                "consent_acknowledged": 1 if data.get("consent_acknowledged", True) else 0,
                "expires_at": expires_at,
                "created_at": created_at,
                "updated_at": now,
            },
        )
        row = conn.execute(
            "SELECT * FROM patient_cases WHERE case_id = ?", (data["case_id"],)
        ).fetchone()
        return dict(row)


def get_patient_case_row(case_id: str) -> Optional[Dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK, get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM patient_cases WHERE case_id = ?", (case_id,)
        ).fetchone()
        if not row:
            return None
        row_dict = dict(row)
        expires_at = row_dict.get("expires_at")
        if expires_at and str(expires_at) < now:
            conn.execute("DELETE FROM patient_cases WHERE case_id = ?", (case_id,))
            return None
        return row_dict


def update_patient_case_status(case_id: str, analysis_status: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK, get_db_connection() as conn:
        conn.execute(
            "UPDATE patient_cases SET analysis_status = ?, updated_at = ? WHERE case_id = ?",
            (analysis_status, now, case_id),
        )


def delete_patient_case_row(case_id: str, owner_user_id: str) -> bool:
    with _DB_LOCK, get_db_connection() as conn:
        cur = conn.execute(
            "DELETE FROM patient_cases WHERE case_id = ? AND owner_user_id = ?",
            (case_id, owner_user_id),
        )
        return cur.rowcount > 0


def cleanup_expired_patient_cases() -> int:
    now = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK, get_db_connection() as conn:
        cur = conn.execute("DELETE FROM patient_cases WHERE expires_at < ?", (now,))
        return cur.rowcount
