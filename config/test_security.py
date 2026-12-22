from django.test import SimpleTestCase
from django.urls import reverse


class SecurityHeaderTests(SimpleTestCase):
    def test_dashboard_has_security_headers(self):
        response = self.client.get(reverse("dashboard:health"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])
        self.assertNotIn("unsafe-inline", response["Content-Security-Policy"].split("script-src", 1)[1].split(";", 1)[0])
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        self.assertIn("geolocation=()", response["Permissions-Policy"])

    def test_django_template_autoescapes_untrusted_model_content(self):
        from django.template import Context, Template
        rendered = Template("{{ value }}").render(Context({"value": "<script>alert(1)</script>"}))
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)
