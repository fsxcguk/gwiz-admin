# Database backup storage configuration

Status: Implemented, pending GitHub Actions configuration and first controlled run.

## Schedule and retention

The workflow runs weekly on Mondays at 02:00 UTC (`0 2 * * 1`). Manual
`workflow_dispatch` remains available. GitHub artifact retention remains 30 days.

The workflow does not trigger a live backup as part of this change.

## Preferred Railway configuration

Set these GitHub Actions **Variables**:

```text
BACKUP_STORAGE_ENDPOINT_URL=https://t3.storageapi.dev
BACKUP_STORAGE_BUCKET_NAME=fsxcg-media-6aiopweqp-jnc
BACKUP_STORAGE_REGION=auto
```

Set these GitHub Actions **Secrets**:

```text
BACKUP_STORAGE_ACCESS_KEY_ID=<Railway bucket access key>
BACKUP_STORAGE_SECRET_ACCESS_KEY=<Railway bucket secret key>
```

The workflow reports provider, bucket, endpoint, region, and credential-presence
booleans only. Credential values are never printed.

All five Railway values are required together. Any partial configuration fails
before database dumping or upload. With all five values present, the AWS CLI is
called with `--endpoint-url https://t3.storageapi.dev` and the Railway bucket.

## Legacy fallback

If none of the Railway backup values are present, the workflow falls back to the
existing AWS secrets: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
`AWS_STORAGE_BUCKET_NAME`, and `AWS_S3_REGION_NAME`. If only some legacy values
are present, the workflow fails before upload.

## Backup format and key protection

The workflow continues to use PostgreSQL 18 `pg_dump` in custom format, validates
the archive with `pg_restore --list`, and uploads the existing key pattern:

```text
database-backups/production/YYYY/MM/fsxcg-postgres-<UTC timestamp>.dump
```

The workflow refuses keys outside `database-backups/production/` and rejects
path traversal. Historical AWS backups are not migrated or modified.

## Manual execution

From GitHub Actions, select **Database Backup**, choose **Run workflow**, and
confirm the target branch. Verify the storage configuration diagnostics before
reviewing the upload result.

## Restoration

Download a selected dump from the configured bucket, verify it with PostgreSQL
18 `pg_restore --list`, and restore it only into an isolated or explicitly
approved PostgreSQL target. Do not restore directly over production without a
separate recovery approval and current backup verification.

## Rollback

To roll back storage delivery, remove all five Railway values so the workflow
uses the existing AWS fallback, or restore the prior workflow revision. Do not
delete Railway objects or AWS backups as part of configuration rollback.

## Shared-bucket security

The bucket also contains migrated media. Backup objects are restricted to the
`database-backups/production/` prefix by workflow validation. Use separate
credentials with only the required backup-prefix permissions where the provider
supports prefix-scoped policies. Never make the bucket public and never reuse
media credentials for GitHub Actions unless explicitly authorized.
