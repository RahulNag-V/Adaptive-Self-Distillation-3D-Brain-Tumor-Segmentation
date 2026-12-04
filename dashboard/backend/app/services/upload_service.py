"""
Upload service handling bounded streaming storage to isolated session directories.
Saves standard filenames: flair.nii.gz, t1.nii.gz, t1ce.nii.gz, t2.nii.gz, seg.nii.gz
Enforces 500 MB upload limit, zero-byte rejection, gzip bomb protection, and NIfTI integrity.
"""
import gzip
import json
import os
import shutil
import zlib
from pathlib import Path
from typing import Dict, Any
from fastapi import HTTPException, UploadFile, status
from app.utils.nifti_utils import (
    MAX_FILE_SIZE,
    get_session_dir,
    get_temp_session_dir,
    resolve_session_input_dir,
    sanitize_filename,
    validate_file_security,
    cleanup_session_dir,
    inspect_nifti_file,
)

CHUNK_SIZE = 1024 * 1024  # 1 MiB streaming chunks
MAX_DECOMPRESSED_NIFTI_BYTES = 1536 * 1024 * 1024  # 1.5 GiB decompression cap

STANDARDIZED_NAMES = {
    "flair": "flair.nii.gz",
    "t1": "t1.nii.gz",
    "t1ce": "t1ce.nii.gz",
    "t2": "t2.nii.gz",
    "seg": "seg.nii.gz",
    "ct": "ct.nii.gz"
}

CANONICAL_KEYS = {
    "flair": "FLAIR",
    "t1": "T1",
    "t1ce": "T1ce",
    "t2": "T2",
    "seg": "seg",
    "ct": "CT"
}


def _verify_gzip_integrity_and_limit(gz_path: Path, max_uncompressed: int = MAX_DECOMPRESSED_NIFTI_BYTES) -> None:
    """Validates gzip magic bytes, stream integrity, and enforces a strict decompression cap."""
    with open(gz_path, "rb") as raw_f:
        magic = raw_f.read(2)
    if magic != b"\x1f\x8b":
        raise ValueError("File does not have a valid gzip header.")

    total_uncompressed = 0
    try:
        with gzip.open(gz_path, "rb") as gz_f:
            while True:
                chunk = gz_f.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_uncompressed += len(chunk)
                if total_uncompressed > max_uncompressed:
                    raise ValueError("Decompressed NIfTI exceeds safe size limit.")
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("Corrupted or truncated gzip archive.") from exc

    if total_uncompressed < 348:
        raise ValueError("Decompressed file is too small to be a valid NIfTI volume.")


def _verify_nifti_header_magic(nii_path: Path) -> None:
    """Verifies NIfTI-1 (offset 344) or NIfTI-2 (offset 4) magic bytes."""
    with open(nii_path, "rb") as f:
        header = f.read(352)
    if len(header) < 348:
        raise ValueError("File is too small to contain a valid NIfTI header.")
    magic_v1 = header[344:348]
    magic_v2 = header[4:8]
    if magic_v1 not in (b"n+1\x00", b"ni1\x00") and magic_v2 not in (b"n+2\x00", b"ni2\x00"):
        raise ValueError("Invalid NIfTI header magic bytes.")


class UploadService:
    @staticmethod
    async def save_session_modalities(
        session_id: str,
        files: Dict[str, UploadFile]
    ) -> Dict[str, Path]:
        """
        Streams uploaded modalities into an isolated session folder using bounded chunks.
        Validates file size (<= 500 MB), non-empty content, gzip/NIfTI integrity, or DICOM structure.
        """
        from app.utils.dicom_utils import process_dicom_upload

        session_dir = get_session_dir(session_id)
        temp_dir = get_temp_session_dir(session_id)
        saved_paths: Dict[str, Path] = {}

        try:
            for mod_key, file_obj in files.items():
                if file_obj is None or not file_obj.filename:
                    continue

                clean_original = sanitize_filename(file_obj.filename)
                is_valid, reason = validate_file_security(clean_original)
                if not is_valid:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Security validation failed for {clean_original}: {reason}",
                    )

                normalized_mod = mod_key.lower()
                target_filename = sanitize_filename(STANDARDIZED_NAMES.get(normalized_mod, f"{normalized_mod}.nii.gz"))
                target_path = (session_dir / target_filename).resolve()
                if session_dir.resolve() not in target_path.parents:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid target file path.",
                    )

                temp_upload = (temp_dir / f"_incoming_{clean_original}").resolve()
                if temp_dir.resolve() not in temp_upload.parents:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid temporary file path.",
                    )

                # Bounded streaming write with running byte counter
                total_bytes = 0
                try:
                    with open(temp_upload, "wb") as out_f:
                        while True:
                            chunk = await file_obj.read(CHUNK_SIZE)
                            if not chunk:
                                break
                            total_bytes += len(chunk)
                            if total_bytes > MAX_FILE_SIZE:
                                raise HTTPException(
                                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                                    detail=f"File '{clean_original}' exceeds maximum allowed size of 500 MB.",
                                )
                            out_f.write(chunk)
                except HTTPException:
                    temp_upload.unlink(missing_ok=True)
                    raise

                if total_bytes == 0:
                    temp_upload.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"File '{clean_original}' is empty (0 bytes).",
                    )

                lower_name = clean_original.lower()

                try:
                    # Handle DICOM file or DICOM zip
                    if lower_name.endswith(".dcm") or lower_name.endswith(".zip"):
                        dcm_meta = process_dicom_upload(
                            temp_upload, target_path, session_id, temp_root=temp_dir
                        )
                        meta_path = session_dir / "dicom_metadata.json"
                        with open(meta_path, "w", encoding="utf-8") as f:
                            json.dump(dcm_meta, f, indent=2)
                    elif lower_name.endswith(".nii.gz"):
                        _verify_gzip_integrity_and_limit(temp_upload)
                        inspect_nifti_file(temp_upload)
                        os.replace(temp_upload, target_path)
                    elif lower_name.endswith(".nii"):
                        _verify_nifti_header_magic(temp_upload)
                        inspect_nifti_file(temp_upload)
                        with open(temp_upload, "rb") as src_f, gzip.open(target_path, "wb") as gz_out:
                            shutil.copyfileobj(src_f, gz_out, length=CHUNK_SIZE)
                    else:
                        raise ValueError("Unsupported medical image format.")
                except HTTPException:
                    raise
                except ValueError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invalid or corrupted medical scan '{clean_original}': {exc}",
                    ) from exc
                except Exception as exc:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Failed to validate uploaded scan '{clean_original}'.",
                    ) from exc
                finally:
                    temp_upload.unlink(missing_ok=True)

                canonical_key = CANONICAL_KEYS.get(normalized_mod, mod_key)
                saved_paths[canonical_key] = target_path

            return saved_paths
        except Exception:
            cleanup_session_dir(session_id)
            raise
        finally:
            try:
                if temp_dir.exists() and not any(temp_dir.iterdir()):
                    temp_dir.rmdir()
            except OSError:
                pass

    @staticmethod
    def get_session_files(session_id: str) -> Dict[str, Path]:
        """
        Retrieves existing modality paths for a given session.
        Uses canonical casing: FLAIR, T1, T1ce, T2, seg, CT.
        """
        session_dir = resolve_session_input_dir(session_id)
        if session_dir is None or not session_dir.exists():
            return {}
        found: Dict[str, Path] = {}
        for mod, standard_name in STANDARDIZED_NAMES.items():
            candidate = session_dir / standard_name
            if candidate.exists():
                canonical_key = CANONICAL_KEYS.get(mod, mod)
                found[canonical_key] = candidate
        return found

    @staticmethod
    def get_session_metadata(session_id: str) -> Dict[str, Any]:
        """Retrieves any de-identified metadata saved for this session."""
        session_dir = resolve_session_input_dir(session_id)
        if session_dir is None:
            return {}
        meta_file = session_dir / "dicom_metadata.json"
        if meta_file.exists():
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}
