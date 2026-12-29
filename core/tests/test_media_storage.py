from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock

from django.core.exceptions import ImproperlyConfigured
from django.core.files.storage import default_storage

from gwiz_admin.media_storage import (
    MediaS3Boto3Storage,
    build_media_storage_settings,
)


BASE_DIR = Path(__file__).resolve().parents[2]


def env(**overrides):
    values = {
        "AWS_ACCESS_KEY_ID": "aws-key",
        "AWS_SECRET_ACCESS_KEY": "aws-secret",
        "AWS_STORAGE_BUCKET_NAME": "aws-media",
        "AWS_S3_REGION_NAME": "us-east-2",
    }
    values.update(overrides)
    return values


class MediaStorageConfigurationTests(TestCase):
    def test_legacy_aws_is_the_default_and_preserves_unsigned_urls(self):
        settings = build_media_storage_settings(env(), base_dir=BASE_DIR)
        options = settings["STORAGES"]["default"]["OPTIONS"]

        self.assertEqual(settings["MEDIA_STORAGE_BACKEND_EFFECTIVE"], "aws_s3")
        self.assertFalse(options["querystring_auth"])
        self.assertTrue(options["file_overwrite"])
        self.assertEqual(
            settings["MEDIA_URL"], "https://aws-media.s3.amazonaws.com/"
        )

    def test_local_does_not_require_aws_credentials(self):
        settings = build_media_storage_settings(
            {"MEDIA_STORAGE_BACKEND": "local"}, base_dir=BASE_DIR
        )

        self.assertEqual(
            settings["STORAGES"]["default"]["BACKEND"],
            "gwiz_admin.media_storage.MediaFileSystemStorage",
        )

    def test_railway_requires_complete_configuration(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "missing"):
            build_media_storage_settings(
                {"MEDIA_STORAGE_BACKEND": "railway"}, base_dir=BASE_DIR
            )

    def test_railway_requires_valid_backend_and_expiration(self):
        railway = env(
            MEDIA_STORAGE_BACKEND="railway",
            MEDIA_STORAGE_ENDPOINT_URL="https://storage.example.test",
            MEDIA_STORAGE_BUCKET_NAME="railway-media",
            MEDIA_STORAGE_REGION="us-east-2",
            MEDIA_STORAGE_ACCESS_KEY_ID="railway-key",
            MEDIA_STORAGE_SECRET_ACCESS_KEY="railway-secret",
            MEDIA_STORAGE_ADDRESSING_STYLE="virtual",
        )
        railway["MEDIA_STORAGE_QUERYSTRING_EXPIRE"] = "0"
        with self.assertRaises(ImproperlyConfigured):
            build_media_storage_settings(railway, base_dir=BASE_DIR)

        railway["MEDIA_STORAGE_QUERYSTRING_EXPIRE"] = "not-an-integer"
        with self.assertRaises(ImproperlyConfigured):
            build_media_storage_settings(railway, base_dir=BASE_DIR)

        with self.assertRaises(ImproperlyConfigured):
            build_media_storage_settings(
                env(MEDIA_STORAGE_BACKEND="unknown"), base_dir=BASE_DIR
            )

    def test_railway_uses_signed_urls_and_private_cache_metadata(self):
        settings = build_media_storage_settings(
            env(
                MEDIA_STORAGE_BACKEND="railway",
                MEDIA_STORAGE_ENDPOINT_URL="https://storage.example.test",
                MEDIA_STORAGE_BUCKET_NAME="railway-media",
                MEDIA_STORAGE_REGION="us-east-2",
                MEDIA_STORAGE_ACCESS_KEY_ID="railway-key",
                MEDIA_STORAGE_SECRET_ACCESS_KEY="railway-secret",
                MEDIA_STORAGE_ADDRESSING_STYLE="path",
                MEDIA_STORAGE_QUERYSTRING_EXPIRE="3600",
            ),
            base_dir=BASE_DIR,
        )
        options = settings["STORAGES"]["default"]["OPTIONS"]

        self.assertTrue(options["querystring_auth"])
        self.assertEqual(options["querystring_expire"], 3600)
        self.assertEqual(options["object_parameters"]["CacheControl"], "private, no-store")
        self.assertIsNone(options["default_acl"])

    def test_media_storage_rejects_backup_prefix(self):
        storage = MediaS3Boto3Storage(
            bucket_name="railway-media",
            endpoint_url="https://storage.example.test",
            access_key="key",
            secret_key="secret",
            region_name="us-east-2",
            querystring_auth=True,
        )
        with self.assertRaisesRegex(ValueError, "database-backups/"):
            storage.url("database-backups/production/2026/01/dump.dump")

    def test_media_storage_generates_a_presigned_url_without_network_access(self):
        storage = MediaS3Boto3Storage(
            bucket_name="railway-media",
            endpoint_url="https://storage.example.test",
            access_key="key",
            secret_key="secret",
            region_name="us-east-2",
            querystring_auth=True,
            querystring_expire=3600,
        )
        client = Mock()
        client.generate_presigned_url.return_value = (
            "https://storage.example.test/railway-media/homepage/test.png?X-Amz-Signature=test"
        )
        storage._connections.connection = Mock(meta=Mock(client=client))

        url = storage.url("homepage/test.png")

        self.assertIn("X-Amz-Signature=test", url)
        client.generate_presigned_url.assert_called_once()


class MediaModelStorageTests(TestCase):
    def test_models_use_django_default_storage(self):
        from booking.models import FitnessClass
        from events.models import Event
        from homepage.models import AboutUs, Assets, Banner, Trainer

        fields = [
            Banner._meta.get_field("logo"),
            Trainer._meta.get_field("profile_image"),
            AboutUs._meta.get_field("cover_image"),
            Assets._meta.get_field("login_cover"),
            FitnessClass._meta.get_field("cover_image"),
            Event._meta.get_field("cover_image"),
        ]
        self.assertTrue(all(field.storage is default_storage for field in fields))

    def test_upload_paths_and_resizing_are_unchanged(self):
        from booking.models import FitnessClass
        from booking.upload import fitness_class_cover_upload_image_path
        from events.models import Event
        from events.upload import event_cover_upload_image_path
        from homepage.models import Banner
        from homepage.upload import homepage_logo_upload_image_path

        banner = Banner(id="banner-id")
        fitness_class = FitnessClass(id="class-id")
        event = Event(id="event-id")

        self.assertEqual(
            homepage_logo_upload_image_path(banner, "logo.png"),
            "homepage/banner/banner-id/logo.png",
        )
        self.assertEqual(
            fitness_class_cover_upload_image_path(fitness_class, "cover.jpg"),
            "booking/fitness_classes/class-id/cover.jpg",
        )
        self.assertEqual(
            event_cover_upload_image_path(event, "cover.jpg"),
            "events/event-id/cover/cover.jpg",
        )
        self.assertEqual(Banner._meta.get_field("img_slide_1").size, [1342, 768])
