# Media Storage Migration

Status: Phase 3 staging integration validation passed; no existing media migration performed.

## Architecture

The backend uses Django's `STORAGES` setting with a centralized default media
storage. Supported backends are:

- `aws_s3` — the default when `MEDIA_STORAGE_BACKEND` is absent. This preserves
  the existing AWS bucket URL format, unsigned URLs, overwrite behavior, and
  object names.
- `railway` — S3-compatible storage with signed URLs and a 3600-second default
  expiration. Objects receive `Cache-Control: private, no-store` metadata.
- `local` — local filesystem storage for isolated development and tests; it does
  not require AWS credentials.

Static files remain on WhiteNoise's compressed manifest storage.

The media storage wrapper rejects the `database-backups/` prefix for media URL,
read, write, existence, and deletion operations. Backup workflow changes are
out of scope for Phase 2.

## Environment variables

Railway requires all of the following:

```text
MEDIA_STORAGE_BACKEND=railway
MEDIA_STORAGE_ENDPOINT_URL=<S3-compatible endpoint>
MEDIA_STORAGE_BUCKET_NAME=<environment bucket>
MEDIA_STORAGE_REGION=<region>
MEDIA_STORAGE_ACCESS_KEY_ID=<access key>
MEDIA_STORAGE_SECRET_ACCESS_KEY=<secret key>
MEDIA_STORAGE_ADDRESSING_STYLE=auto|virtual|path
MEDIA_STORAGE_QUERYSTRING_EXPIRE=3600
```

`MEDIA_STORAGE_QUERYSTRING_EXPIRE` must be a positive integer. Partial Railway
configuration fails during Django settings initialization; it does not fall
back to AWS.

Legacy AWS variables remain supported:

```text
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
AWS_STORAGE_BUCKET_NAME
AWS_S3_REGION_NAME
```

No media `public/` prefix is introduced. The existing upload prefixes are
preserved, including `homepage/`, `service/`, `contact/`, `footer/`, `assets/`,
`booking/fitness_classes/`, and `events/`.

## Model storage changes

The explicit `S3Boto3Storage()` instances in `homepage`, `booking`, and `events`
now use Django's centralized `default_storage`. Upload functions, image field
types, resizing, overwrite behavior, and database object names remain unchanged.

No historical migration files were edited.

## Compatibility and rollback

With no `MEDIA_STORAGE_BACKEND` set, the effective backend is `aws_s3` and the
legacy AWS URL behavior remains active. AWS credentials and access should remain
available throughout staging validation and the production rollback window.

Railway must use separate private buckets and credentials per environment.
Media and future database backups may share an environment bucket only under
separate prefixes; the application media storage cannot access
`database-backups/`.

## Staging validation procedure

1. Configure only the staging Railway media variables in an isolated staging
   deployment.
2. Confirm Django starts and reports the expected backend without contacting a
   production database.
3. Upload a synthetic image through the existing admin workflow.
4. Confirm the stored object name matches the existing upload prefix.
5. Confirm the response URL is complete, signed, and expires after the configured
   interval.
6. Confirm object metadata includes `Cache-Control: private, no-store`.
7. Exercise image rendering, replacement, deletion, and missing-object behavior.
8. Confirm attempts to read or write `database-backups/` fail.
9. Confirm switching back to legacy AWS settings restores the previous URL form.

## Phase 4 frontend compatibility status

Phase 4 implementation and local validation updated the Angular frontend to
support private-bucket signed media URLs without changing the backend API
contract. Homepage assets and contact data now use a bounded 45-minute
in-memory cache, below the configured 3600-second signed URL lifetime. Expired
asset data is refetched, concurrent requests are deduplicated, and asset-backed
page heroes perform at most one refresh after an image error before retaining
the existing fallback image.

Signed URLs are preserved byte-for-byte. The shared page hero and top-bar logo
no longer append cache-buster query parameters to presigned URLs; legacy AWS,
local, and public URLs retain their existing cache-busting behavior. Signed
URLs are not written to browser storage.

## Outstanding `LOGO_URL` decision

`LOGO_URL` has an AWS URL fallback and is consumed by generated ticket/booking
email template data. It must remain a permanent provider-independent HTTPS URL;
an expiring Railway signed URL must never be configured here. No new public
endpoint or hosting decision was assumed in Phase 4, so the existing logo
delivery setting remains unchanged. Generated booking and ticket PDFs do not
currently embed a remote logo, which avoids putting an expiring media URL into
PDF output. The existing bundled admin brand SVG/PNG assets remain candidates
for a future PDF-specific local asset change if appearance requirements call
for one.

## Phase 4 validation

The frontend audit covered homepage banners/assets, authentication and page
heroes, trainer profiles, fitness classes, events, personal bookings, tickets,
and direct image/background bindings. No browser-storage persistence of signed
URLs was found. Direct API-backed model media is fetched on page load rather
than held in an indefinite frontend replay cache; the shared asset endpoints
now have the bounded refresh behavior described above.

Automated frontend coverage added checks for cache expiry, concurrent request
deduplication, explicit one-shot refresh, complete signed URL preservation, and
legacy URL cache-busting. The focused Phase 4 media specs passed 6/6 and the
Angular production build passed. The repository-wide Angular suite remains
red at 129 pre-existing fixture/configuration failures and 42 passing specs,
primarily from missing test providers/assets outside this change. The remaining acceptance item is browser-level
verification of a 403/expired image in a long-lived session, including the
existing placeholder/error presentation. No deployment was performed.

## Migration-state findings

Changing model field storage from explicit `S3Boto3Storage()` instances to
Django's `default_storage` produces `AlterField` migration state operations for
the affected image fields. The generated migrations are:

- `booking/migrations/0016_alter_fitnessclass_cover_image.py`
- `events/migrations/0008_alter_event_cover_image.py`
- `homepage/migrations/0033_alter_aboutus_about_us_homepage_image1_and_more.py`

Each migration uses `SeparateDatabaseAndState` with state-only `AlterField`
operations and an empty `database_operations` list. `sqlmigrate` was run for all
three migrations and produced explicit no-op SQL; no physical schema changes are
required. Historical migrations were preserved.

The repository declares Python 3.12.2 in `runtime.txt`. The available local
virtual environment is Python 3.12.2, and staging resolved Python 3.12.16.
Django 6.0, reportlab 4.2.5, and the pinned storage packages import
successfully under the validated runtime.

## Phase 3 live validation status

### Phase 3 completion

Status: PASS for the authorized staging integration validation.

Verified effective configuration on `wholesome-vitality` / `staging` / `ADMIN`:

- Backend: `railway`
- Bucket: `fsxcg-media-staging-xfu8ko`
- Endpoint: `https://t3.storageapi.dev`
- Region: `auto`
- Addressing: `virtual`
- Signed URL expiry: `3600`
- Cache-Control: `private, no-store`

The synthetic validation used a unique `storage-test/<uuid>/` prefix and passed
JPEG and PNG upload, existence, retrieval, SHA-256 integrity, content types,
signed URL generation, `X-Amz-Expires=3600`, signed HTTP status 200, unsigned
HTTP rejection, relative path preservation, overwrite behavior, and deletion.
The Homepage banner, Trainer profile, Homepage assets, Fitness class, and Event
representative fields resolved to centralized storage; upload paths, image
resizing configuration, serialized image URLs, and `database-backups/` prefix
rejection were verified using synthetic data and a disposable local SQLite
database. Cleanup completed successfully and the synthetic prefix was empty.

Regression validation also passed: focused storage tests (9), full Django suite
(51), Django checks, migration drift check, and `git diff --check`. No
production resources, existing AWS media, staging database records, frontend
code, or backup workflows were modified.

## Phase 4C browser acceptance status

Read-only Railway verification confirmed `wholesome-vitality` / `staging` with
healthy `ADMIN` and `WEB` services. ADMIN resolved to the approved media
destination (`railway`, bucket `fsxcg-media-staging-xfu8ko`, endpoint
`https://t3.storageapi.dev`, region `auto`, virtual addressing, expiry `3600`).
Media object configuration retains `Cache-Control: private, no-store`.

The staging WEB static asset
`https://web-staging-18d84cf0.up.railway.app/assets/img/all-images/default-footer-logo.png`
returned HTTP 200 with content type `image/png` and immutable public caching.
It has no signed query string and no AWS dependency. No production resource was
accessed or modified.

Interactive browser acceptance was not claimed because browser automation was
unavailable. The outstanding manual checks are signed URL rendering across the
listed media consumers, responsive layouts, controlled 403/expiry recovery,
single-refresh retry behavior, placeholder fallback, and concurrent refresh
deduplication. Proposed email values are documented in the frontend
compatibility document; production configuration remains unchanged.

## Phase 5D staging media migration

Status: PASS for the authorized staging media migration.

The approved source was `gwiz-qa` in `us-east-2`, and the approved Railway
destination was `fsxcg-media-staging-xfu8ko` at `https://t3.storageapi.dev` in
region `auto`. Temporary underscore-based Rclone remotes were created only in
the child process environment so source and destination credentials remained
separate and were not persisted.

The pre-copy inventory exactly matched the approved Phase 5C inventory:

- 7 objects
- 787,207 bytes
- All objects under `assets/`
- Destination empty before copy

The copy used `--ignore-existing`, `--metadata`, and
`--metadata-set "cache-control=private, no-store"`. Seven objects were copied
with their original relative paths. The destination inventory then contained
exactly 7 objects totaling 787,207 bytes.

Verification passed:

- `rclone check --one-way --download`: 7 matching files, 0 differences
- All destination objects retained `image/jpeg` content type
- All destination objects returned `Cache-Control: private, no-store`
- Signed HTTP retrieval returned 200 for all 7 objects
- Unsigned HTTP retrieval returned 403 for all 7 objects
- Repeat dry run reported 0 B additional transfers and 7/7 checks

No source objects were deleted or modified. `database-backups/` and all
unclassified prefixes were excluded. No database references, production
resources, or application code were changed. Temporary migration scripts and
credential environment configuration were removed after verification.

## Phase 6B production media migration

Status: PASS for the authorized production object copy. Application cutover
was not performed.

The approved source was `gwiz-prod` in `us-east-2`. The destination was the
Railway bucket `fsxcg-media-6aiopweqp-jnc` at `https://t3.storageapi.dev`,
using region `auto` and virtual-host addressing. Temporary underscore-based
Rclone remotes were recreated only in the child-process environment; no
credentials were printed or persisted.

The pre-copy inventory exactly matched Phase 6A:

- 45 objects
- 9,835,014 bytes
- Destination empty under all approved prefixes

The copy used `--ignore-existing`, `--metadata`, and
`--metadata-set "cache-control=private, no-store"`, preserving all original
object keys. Verification passed:

- Destination contained exactly 45 objects totaling 9,835,014 bytes
- Object keys and sizes matched the AWS source
- Content types matched the source objects
- All destination objects had `Cache-Control: private, no-store`
- `rclone check --one-way --download` passed for every approved prefix
- Signed HTTP retrieval returned 200
- Unsigned HTTP retrieval returned 403
- Repeat dry run reported zero additional transfers

The approved prefixes were `homepage/`, `service/`, `contact/`, `footer/`,
`assets/`, `booking/`, and `events/`. `database-backups/` and unclassified
objects were excluded. AWS source objects, database references, and ADMIN
variables were not changed. Temporary migration code and credential
environment configuration were removed after verification.
