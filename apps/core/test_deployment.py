import json
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

# 50+ chars and >= 5 unique chars so Django's security.W009 key check passes in tests.
TEST_PROD_SECRET_KEY = "test-only-production-secret-key-do-not-reuse-1234567890"
# Syntax-only test configuration; never triggers real SMTP network delivery.
TEST_PROD_EMAIL_ENV = {
    "DJANGO_ENV": "production",
    "DJANGO_DEBUG": "False",
    "DJANGO_SECRET_KEY": TEST_PROD_SECRET_KEY,
    "DJANGO_EMAIL_HOST": "smtp.example.invalid",
    "DJANGO_DEFAULT_FROM_EMAIL": "noreply@nexora.example",
}


def _run_python_with_env(code, env_overrides):
    env = os.environ.copy()
    env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(settings.BASE_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _setup_code(extra_code=""):
    return (
        "import json, os, django; "
        "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); "
        "django.setup(); "
        + extra_code
    )


class EmailSettingsTests(SimpleTestCase):
    def test_development_uses_console_mailer_backend_and_defaults(self):
        result = _run_python_with_env(
            _setup_code(
                "from django.conf import settings; "
                "from django.core.mail import mailers; "
                "print(json.dumps({"
                "'backend': settings.MAILERS['default']['BACKEND'], "
                "'module': type(mailers.default).__module__, "
                "'from_email': settings.DEFAULT_FROM_EMAIL, "
                "'server_email': settings.SERVER_EMAIL"
                "}))"
            ),
            {
                "DJANGO_ENV": "development",
                "DJANGO_DEBUG": "True",
                "DJANGO_SECRET_KEY": TEST_PROD_SECRET_KEY,
                "DJANGO_EMAIL_HOST": "",
                "DJANGO_DEFAULT_FROM_EMAIL": "webmaster@localhost",
                "DJANGO_SERVER_EMAIL": "ops@nexora.example",
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout.strip())
        self.assertEqual(data["backend"], "django.core.mail.backends.console.EmailBackend")
        self.assertEqual(data["module"], "django.core.mail.backends.console")
        self.assertEqual(data["from_email"], "webmaster@localhost")
        self.assertEqual(data["server_email"], "ops@nexora.example")

    def test_current_env_settings_module_uses_console_mailer(self):
        # Django's test runner swaps settings.MAILERS to locmem, so inspect the
        # loaded config.settings module to verify the unchanged local .env.
        import config.settings as project_settings

        self.assertEqual(
            project_settings.MAILERS["default"]["BACKEND"],
            "django.core.mail.backends.console.EmailBackend",
        )
        self.assertEqual(
            settings.MAILERS["default"]["BACKEND"],
            "django.core.mail.backends.locmem.EmailBackend",
        )

    def test_production_uses_smtp_mailer_backend(self):
        result = _run_python_with_env(
            _setup_code(
                "from django.conf import settings; "
                "from django.core.mail import mailers; "
                "conn = mailers.default; "
                "print(json.dumps({"
                "'backend': settings.MAILERS['default']['BACKEND'], "
                "'host': conn.host, 'port': conn.port, 'timeout': conn.timeout, "
                "'use_tls': conn.use_tls, 'use_ssl': conn.use_ssl, "
                "'from_email': settings.DEFAULT_FROM_EMAIL, "
                "'server_email': settings.SERVER_EMAIL"
                "}))"
            ),
            TEST_PROD_EMAIL_ENV,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout.strip())
        self.assertEqual(data["backend"], "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual(data["host"], "smtp.example.invalid")
        self.assertEqual(data["port"], 587)
        self.assertEqual(data["timeout"], 10)
        self.assertTrue(data["use_tls"])
        self.assertFalse(data["use_ssl"])
        self.assertEqual(data["from_email"], "noreply@nexora.example")
        self.assertEqual(data["server_email"], "noreply@nexora.example")

    def test_production_fails_safely_when_email_host_missing(self):
        result = _run_python_with_env(
            _setup_code(),
            {**TEST_PROD_EMAIL_ENV, "DJANGO_EMAIL_HOST": ""},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn("DJANGO_EMAIL_HOST", result.stderr)

    def test_production_requires_valid_non_localhost_sender_emails(self):
        invalid_senders = [
            "",
            "webmaster@localhost",
            "not-an-email",
            "bad\n@nexora.example",
            "noreply@nexora.example extra text",
            "Nexora <noreply@nexora.example> trailing",
            "noreply@nexora.example (comment)",
            "noreply@nexora.example, other@nexora.example",
            "noreply@nexora.example; other@nexora.example",
            "bad <noreply@nexora.example",
            "Group: noreply@nexora.example;",
        ]
        for sender in invalid_senders:
            with self.subTest(sender=sender):
                result = _run_python_with_env(
                    _setup_code(),
                    {**TEST_PROD_EMAIL_ENV, "DJANGO_DEFAULT_FROM_EMAIL": sender},
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ImproperlyConfigured", result.stderr)
                self.assertIn("DJANGO_DEFAULT_FROM_EMAIL", result.stderr)

        display_name_sender = _run_python_with_env(
            _setup_code(
                "from django.conf import settings; print(settings.DEFAULT_FROM_EMAIL)"
            ),
            {
                **TEST_PROD_EMAIL_ENV,
                "DJANGO_DEFAULT_FROM_EMAIL": "Nexora Technologies <noreply@nexora.example>",
            },
        )
        self.assertEqual(display_name_sender.returncode, 0, display_name_sender.stderr)
        self.assertEqual(
            display_name_sender.stdout.strip(),
            "Nexora Technologies <noreply@nexora.example>",
        )

        bad_server_email = _run_python_with_env(
            _setup_code(),
            {**TEST_PROD_EMAIL_ENV, "DJANGO_SERVER_EMAIL": "root@localhost"},
        )
        self.assertNotEqual(bad_server_email.returncode, 0)
        self.assertIn("ImproperlyConfigured", bad_server_email.stderr)
        self.assertIn("DJANGO_SERVER_EMAIL", bad_server_email.stderr)

    def test_production_rejects_tls_and_ssl_together(self):
        result = _run_python_with_env(
            _setup_code(),
            {
                **TEST_PROD_EMAIL_ENV,
                "DJANGO_EMAIL_USE_TLS": "True",
                "DJANGO_EMAIL_USE_SSL": "True",
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn("DJANGO_EMAIL_USE_TLS", result.stderr)

    def test_production_validates_smtp_port(self):
        for bad_port in ("0", "-1", "65536", "abc"):
            with self.subTest(port=bad_port):
                result = _run_python_with_env(
                    _setup_code(),
                    {**TEST_PROD_EMAIL_ENV, "DJANGO_EMAIL_PORT": bad_port},
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ImproperlyConfigured", result.stderr)
                self.assertIn("DJANGO_EMAIL_PORT", result.stderr)

    def test_production_validates_smtp_timeout(self):
        for bad_timeout in ("0", "-5", "nan", "inf", "abc"):
            with self.subTest(timeout=bad_timeout):
                result = _run_python_with_env(
                    _setup_code(),
                    {**TEST_PROD_EMAIL_ENV, "DJANGO_EMAIL_TIMEOUT": bad_timeout},
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ImproperlyConfigured", result.stderr)
                self.assertIn("DJANGO_EMAIL_TIMEOUT", result.stderr)

        fractional = _run_python_with_env(
            _setup_code(
                "from django.core.mail import mailers; print(mailers.default.timeout)"
            ),
            {**TEST_PROD_EMAIL_ENV, "DJANGO_EMAIL_TIMEOUT": "2.5"},
        )
        self.assertEqual(fractional.returncode, 0, fractional.stderr)
        self.assertEqual(fractional.stdout.strip(), "2.5")

    def test_production_deploy_checks_report_all_errors_and_warnings(self):
        result = _run_python_with_env(
            _setup_code(
                "from django.core.checks import run_checks; "
                "issues = run_checks(include_deployment_checks=True); "
                "print(json.dumps([{'id': i.id, 'level': i.level, 'msg': i.msg} for i in issues]))"
            ),
            TEST_PROD_EMAIL_ENV,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        issues = json.loads(result.stdout.strip())
        errors = [i for i in issues if i["level"] >= 40]
        warnings = [i for i in issues if 30 <= i["level"] < 40]

        self.assertEqual(errors, [], f"Deployment errors found: {errors}")

        # Report every warning explicitly; only allow the two intentional HSTS
        # warnings (subdomains/preload remain False until HTTPS is confirmed).
        warning_ids = {w["id"] for w in warnings}
        allowed_hsts_warnings = {"security.W005", "security.W021"}
        unexpected = [w for w in warnings if w["id"] not in allowed_hsts_warnings]
        self.assertEqual(
            unexpected,
            [],
            f"Unexpected deployment warnings: {unexpected} (all warnings: {warnings})",
        )
        self.assertTrue(
            warning_ids <= allowed_hsts_warnings,
            f"All reported warnings: {warnings}",
        )


class CacheSettingsTests(SimpleTestCase):
    def test_development_uses_locmem_cache(self):
        result = _run_python_with_env(
            _setup_code(
                "from django.conf import settings; "
                "print(json.dumps(settings.CACHES['default']))"
            ),
            {
                "DJANGO_ENV": "development",
                "DJANGO_DEBUG": "True",
                "DJANGO_SECRET_KEY": TEST_PROD_SECRET_KEY,
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout.strip())
        self.assertEqual(data["BACKEND"], "django.core.cache.backends.locmem.LocMemCache")
        self.assertEqual(data["TIMEOUT"], 3600)

    def test_production_uses_database_cache(self):
        result = _run_python_with_env(
            _setup_code(
                "from django.conf import settings; "
                "print(json.dumps(settings.CACHES['default']))"
            ),
            TEST_PROD_EMAIL_ENV,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout.strip())
        self.assertEqual(data["BACKEND"], "django.core.cache.backends.db.DatabaseCache")
        self.assertEqual(data["LOCATION"], "nexora_cache_table")
        self.assertEqual(data["TIMEOUT"], 3600)
        self.assertEqual(data["OPTIONS"]["MAX_ENTRIES"], 10000)