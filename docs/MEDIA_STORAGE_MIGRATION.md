# Media Storage Migration

Status: Implemented in Phase 2; provider validation and live migration remain unverified.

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

## Outstanding frontend issues

The Angular frontend accepts absolute media URLs, but it has no signed-URL
refresh or expiry recovery. Its asset service also caches asset responses with
`shareReplay(1)`. Phase 4 must decide whether to add refresh/retry behavior or
use a stable backend media delivery endpoint.

## Outstanding `LOGO_URL` decision

`LOGO_URL` has an AWS URL fallback and is consumed by generated ticket/booking
PDF and email code. It was intentionally not changed in Phase 2. A stable
non-expiring logo delivery approach must be selected before AWS media access is
removed; email/PDF generation remains unchanged in this phase.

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

The repository declares Python 3.11.8 in `runtime.txt`; the available local
virtual environment is Python 3.12.2. Django 6.0, reportlab 4.2.5, and the pinned
storage packages import successfully under Python 3.12.2, and the full local test
suite passes. The 3.11.8 versus 3.12.2 deployment-runtime discrepancy remains
technical debt pending deployment runtime verification.

## Phase 3 live validation status

This section is superseded by the ADMIN recovery investigation below.

### ADMIN recovery investigation

Status: blocked pending staging configuration and deployment; no live storage
writes were performed.

The repository `runtime.txt` has since been corrected to Python 3.12.2. The
staging `RAILPACK_PYTHON_VERSION=3.13` variable still overrides it and must be
changed or removed.

The authenticated FSXCG workspace resolved the staging project as Railway
project `wholesome-vitality`, environment `staging`, service `ADMIN`. The latest
deployment crashed during Gunicorn worker boot because source `psycopg2` was
installed alongside `psycopg2-binary`; the source driver failed to load
`libpq.so.5`. Staging also has no `MEDIA_STORAGE_*` variables and still exposes
legacy AWS media variables. No credentials were displayed, no objects or
database records were created, and no cleanup was needed. Live object,
model-integration, signed-URL, and provider compatibility checks remain
unverified until ADMIN is healthy and the approved Railway bucket variables are
present.

Status: Blocked at safety preflight; no live storage writes were performed.

The approved destination was supplied as project `GWiz/FSXG`, environment
`staging`, bucket service `fsxcg-media-staging`, bucket
`fsxcg-media-staging-xfu8ko`, endpoint `https://t3.storageapi.dev`, region
`auto`, and virtual addressing. The local process did not contain Railway media
variables, while the checked-in `dev.env` and `qa.env` files refer to legacy AWS
configuration and were not used.

The authenticated Railway workspace read during preflight exposed only the
project `positive-embrace`; it did not expose an identifiable `GWiz/FSXG`
project, and the repository was not linked to a Railway project. Because the
authorized bucket could not be verified in the authenticated workspace, the
required stop condition applied. No Railway credentials were displayed or
requested, no objects or database records were created, and no cleanup was
needed. All object-level, model-integration, signed-URL, and provider
compatibility checks remain unverified pending access to the correct staging
project/workspace.
