"""Centralized media-storage configuration and media-only storage guards."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping

from django.core.exceptions import ImproperlyConfigured
from django.core.files.storage import FileSystemStorage
from storages.backends.s3boto3 import S3Boto3Storage

SUPPORTED_MEDIA_STORAGE_BACKENDS = {"local", "aws_s3", "railway"}
DEFAULT_RAILWAY_QUERYSTRING_EXPIRE = 3600
BACKUP_PREFIX = "database-backups/"


def _required(environment: Mapping[str, str], names: tuple[str, ...], *, context: str) -> dict[str, str]:
    missing = [name for name in names if not environment.get(name, "").strip()]
    if missing:
        raise ImproperlyConfigured(
            f"Incomplete {context} media storage configuration; missing: {', '.join(missing)}"
        )
    return {name: environment[name].strip() for name in names}


def _expiration(environment: Mapping[str, str]) -> int:
    raw = environment.get(
        "MEDIA_STORAGE_QUERYSTRING_EXPIRE",
        str(DEFAULT_RAILWAY_QUERYSTRING_EXPIRE),
    ).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ImproperlyConfigured(
            "MEDIA_STORAGE_QUERYSTRING_EXPIRE must be a positive integer"
        ) from exc
    if value <= 0:
        raise ImproperlyConfigured(
            "MEDIA_STORAGE_QUERYSTRING_EXPIRE must be a positive integer"
        )
    return value


def build_media_storage_settings(
    environment: Mapping[str, str] | None = None,
    *,
    base_dir: Path,
) -> dict[str, object]:
    """Build Django ``STORAGES`` and media URL settings without touching a provider."""

    environment = environment or os.environ
    backend = environment.get("MEDIA_STORAGE_BACKEND", "aws_s3").strip().lower()
    if backend not in SUPPORTED_MEDIA_STORAGE_BACKENDS:
        supported = ", ".join(sorted(SUPPORTED_MEDIA_STORAGE_BACKENDS))
        raise ImproperlyConfigured(
            f"Invalid MEDIA_STORAGE_BACKEND '{backend}'. Expected one of: {supported}"
        )
    if "MEDIA_STORAGE_QUERYSTRING_EXPIRE" in environment:
        _expiration(environment)

    staticfiles = {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    }

    if backend == "local":
        return {
            "STORAGES": {
                "default": {
                    "BACKEND": "gwiz_admin.media_storage.MediaFileSystemStorage",
                    "OPTIONS": {
                        "location": str(base_dir / "media"),
                        "base_url": "/media/",
                    },
                },
                "staticfiles": staticfiles,
            },
            "MEDIA_URL": "/media/",
            "MEDIA_ROOT": base_dir / "media",
            "MEDIA_STORAGE_BACKEND_EFFECTIVE": backend,
        }

    if backend == "railway":
        values = _required(
            environment,
            (
                "MEDIA_STORAGE_ENDPOINT_URL",
                "MEDIA_STORAGE_BUCKET_NAME",
                "MEDIA_STORAGE_REGION",
                "MEDIA_STORAGE_ACCESS_KEY_ID",
                "MEDIA_STORAGE_SECRET_ACCESS_KEY",
                "MEDIA_STORAGE_ADDRESSING_STYLE",
            ),
            context="Railway",
        )
        addressing_style = values["MEDIA_STORAGE_ADDRESSING_STYLE"]
        if addressing_style not in {"auto", "virtual", "path"}:
            raise ImproperlyConfigured(
                "MEDIA_STORAGE_ADDRESSING_STYLE must be one of: auto, virtual, path"
            )
        return {
            "STORAGES": {
                "default": {
                    "BACKEND": "gwiz_admin.media_storage.MediaS3Boto3Storage",
                    "OPTIONS": {
                        "access_key": values["MEDIA_STORAGE_ACCESS_KEY_ID"],
                        "secret_key": values["MEDIA_STORAGE_SECRET_ACCESS_KEY"],
                        "bucket_name": values["MEDIA_STORAGE_BUCKET_NAME"],
                        "region_name": values["MEDIA_STORAGE_REGION"],
                        "endpoint_url": values["MEDIA_STORAGE_ENDPOINT_URL"],
                        "addressing_style": addressing_style,
                        "querystring_auth": True,
                        "querystring_expire": _expiration(environment),
                        "file_overwrite": True,
                        "default_acl": None,
                        "object_parameters": {"CacheControl": "private, no-store"},
                    },
                },
                "staticfiles": staticfiles,
            },
            # S3Storage.url() generates the complete signed URL. This value is only
            # retained as a conventional Django media setting and is not hardcoded.
            "MEDIA_URL": "/media/",
            "MEDIA_ROOT": base_dir / "media",
            "MEDIA_STORAGE_BACKEND_EFFECTIVE": backend,
        }

    values = _required(
        environment,
        (
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
            "AWS_STORAGE_BUCKET_NAME",
            "AWS_S3_REGION_NAME",
        ),
        context="legacy AWS",
    )
    return {
        "STORAGES": {
            "default": {
                "BACKEND": "gwiz_admin.media_storage.MediaS3Boto3Storage",
                "OPTIONS": {
                    "access_key": values["AWS_ACCESS_KEY_ID"],
                    "secret_key": values["AWS_SECRET_ACCESS_KEY"],
                    "bucket_name": values["AWS_STORAGE_BUCKET_NAME"],
                    "region_name": values["AWS_S3_REGION_NAME"],
                    "signature_version": "s3v4",
                    "querystring_auth": False,
                    "file_overwrite": True,
                    "default_acl": None,
                },
            },
            "staticfiles": staticfiles,
        },
        "MEDIA_URL": f"https://{values['AWS_STORAGE_BUCKET_NAME']}.s3.amazonaws.com/",
        "MEDIA_ROOT": base_dir / "media",
        "MEDIA_STORAGE_BACKEND_EFFECTIVE": backend,
    }


def _assert_media_name(name: str) -> None:
    normalized = str(name).lstrip("/")
    if normalized == BACKUP_PREFIX.rstrip("/") or normalized.startswith(BACKUP_PREFIX):
        raise ValueError("Media storage cannot access the database-backups/ prefix")


class MediaS3Boto3Storage(S3Boto3Storage):
    """S3-compatible storage restricted to media objects."""

    def save(self, name, content, max_length=None):
        _assert_media_name(name)
        return super().save(name, content, max_length=max_length)

    def url(self, name, parameters=None, expire=None, http_method=None):
        _assert_media_name(name)
        return super().url(name, parameters=parameters, expire=expire, http_method=http_method)

    def open(self, name, mode="rb"):
        _assert_media_name(name)
        return super().open(name, mode=mode)

    def exists(self, name):
        _assert_media_name(name)
        return super().exists(name)

    def delete(self, name):
        _assert_media_name(name)
        return super().delete(name)


class MediaFileSystemStorage(FileSystemStorage):
    """Local development storage with the same backup-prefix guard."""

    def save(self, name, content, max_length=None):
        _assert_media_name(name)
        return super().save(name, content, max_length=max_length)

    def url(self, name):
        _assert_media_name(name)
        return super().url(name)

    def open(self, name, mode="rb"):
        _assert_media_name(name)
        return super().open(name, mode=mode)

    def exists(self, name):
        _assert_media_name(name)
        return super().exists(name)

    def delete(self, name):
        _assert_media_name(name)
        return super().delete(name)
