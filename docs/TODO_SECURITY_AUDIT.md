# Media Storage Security Audit TODO

Status: Deferred controls identified during Phase 2; no business permissions were changed.

## Upload validation

- Define and enforce maximum image size per field/workflow.
- Define an allowlist for MIME types and extensions.
- Verify decoded image content rather than trusting filenames or MIME headers.
- Review image resizing and decompression-bomb handling.

## Object lifecycle

- Design orphan-object detection and cleanup.
- Define whether replacement uploads should delete prior objects.
- Review the security and operational consequences of the existing
  `AWS_S3_FILE_OVERWRITE=True` behavior.

## Authorization and exposure

- Confirm that homepage, event, class, profile, and asset images are intentionally
  public.
- Classify any future documents, attachments, or member-specific media as private.
- Add object-level authorization before exposing restricted media through URLs.
- Decide whether signed URLs are sufficient for currently public media.

## Signed URL caching

- Define expiration and refresh behavior for browser clients.
- Ensure private media is not cached by shared proxies or browser caches.
- Review Angular asset-service caching and retry behavior for expired URLs.

## Shared bucket isolation

- Use separate buckets and credentials for development, staging, and production.
- Enforce prefix separation between media and `database-backups/`.
- Verify that media credentials cannot list, read, write, or delete backup objects.
- Verify that backup credentials cannot modify media objects unless explicitly
  required by the migration process.

## Backup protection

- Define backup encryption requirements.
- Define backup retention and deletion requirements.
- Review access to GitHub Actions artifacts, currently retained for 30 days.
- Add restore validation and integrity verification.
- Confirm workflow logs never expose database URLs or storage credentials.
