from django.test import TestCase


class SitemapTests(TestCase):
    def test_sitemap_lists_home_page(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        self.assertIn("xml", response["Content-Type"])
        self.assertContains(response, "<loc>http://testserver/</loc>")

    def test_sitemap_does_not_expose_admin_or_contact(self):
        response = self.client.get("/sitemap.xml")
        self.assertNotContains(response, "admin")
        self.assertNotContains(response, "contact")


class RobotsTests(TestCase):
    def test_robots_content(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/plain", response["Content-Type"])
        self.assertContains(response, "User-agent: *")
        self.assertContains(response, "Disallow: /contact/")
        self.assertContains(response, "Sitemap: http://testserver/sitemap.xml")

    def test_robots_does_not_advertise_admin(self):
        response = self.client.get("/robots.txt")
        self.assertNotContains(response, "admin")

    def test_robots_rejects_post(self):
        self.assertEqual(self.client.post("/robots.txt").status_code, 405)