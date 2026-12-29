from pathlib import Path
import unittest


WORKFLOW = Path(__file__).parents[1] / ".github" / "workflows" / "database-backup.yaml"


class DatabaseBackupWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_weekly_schedule_and_manual_dispatch(self):
        self.assertIn("cron: '0 2 * * 1'", self.text)
        self.assertIn("workflow_dispatch:", self.text)
        self.assertNotIn("cron: '0 2 * * *'", self.text)

    def test_complete_railway_configuration_is_supported(self):
        for name in (
            "vars.BACKUP_STORAGE_ENDPOINT_URL",
            "vars.BACKUP_STORAGE_BUCKET_NAME",
            "vars.BACKUP_STORAGE_REGION",
            "secrets.BACKUP_STORAGE_ACCESS_KEY_ID",
            "secrets.BACKUP_STORAGE_SECRET_ACCESS_KEY",
        ):
            self.assertIn(name, self.text)
        self.assertIn('provider="railway"', self.text)
        self.assertIn('endpoint_args=(--endpoint-url "$BACKUP_STORAGE_ENDPOINT_URL")', self.text)
        self.assertIn('export AWS_DEFAULT_REGION=auto', self.text)

    def test_partial_configuration_is_rejected(self):
        self.assertIn("Backup Railway configuration must be complete", self.text)
        self.assertIn("Backup Railway configuration is partial; refusing upload", self.text)

    def test_legacy_aws_fallback_remains_available(self):
        self.assertIn('provider="aws-legacy"', self.text)
        self.assertIn('endpoint_args=()', self.text)
        self.assertIn("secrets.AWS_STORAGE_BUCKET_NAME", self.text)
        self.assertIn("secrets.AWS_S3_REGION_NAME", self.text)

    def test_aws_sts_authentication_cannot_run_in_railway_mode(self):
        self.assertNotIn("configure-aws-credentials", self.text)
        self.assertNotIn("aws sts", self.text.lower())
        railway_branch = self.text.split('if [ "$railway_value_count" -eq 5 ]; then', 1)[1].split('elif [ "$railway_value_count" -eq 0 ]; then', 1)[0]
        self.assertIn('export AWS_ACCESS_KEY_ID="$BACKUP_STORAGE_ACCESS_KEY_ID"', railway_branch)
        self.assertIn('export AWS_SECRET_ACCESS_KEY="$BACKUP_STORAGE_SECRET_ACCESS_KEY"', railway_branch)
        self.assertIn('export AWS_DEFAULT_REGION=auto', railway_branch)
        self.assertIn('--endpoint-url "$BACKUP_STORAGE_ENDPOINT_URL"', railway_branch)

    def test_upload_destination_and_prefix_are_protected(self):
        self.assertIn('s3://${upload_bucket}/${S3_KEY}', self.text)
        self.assertGreaterEqual(self.text.count("database-backups/production/*"), 2)
        self.assertIn("path traversal", self.text)
        self.assertIn('filename="fsxcg-postgres-${timestamp}.dump"', self.text)
        self.assertIn('artifact_name="fsxcg-postgres-${timestamp}"', self.text)
        self.assertIn("retention-days: 30", self.text)


if __name__ == "__main__":
    unittest.main()
