from django.test import TestCase
from django.urls import reverse

class DemoExperienceTests(TestCase):
    def test_demo_overview_loads_without_provider_configuration(self):
        response = self.client.get(reverse("demos:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Preloaded demo")
        self.assertContains(response, "No API key required")

    def test_each_demo_section_is_available(self):
        for section in ("chat", "debate", "judge", "evidence", "guide", "topics"):
            with self.subTest(section=section):
                response = self.client.get(reverse("demos:home"), {"view": section})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Demo mode")

    def test_topic_selection_uses_curated_examples(self):
        response = self.client.get(reverse("demos:home"), {"view": "topics", "topic": "remote-work"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Should companies make remote work the default?")

    def test_unknown_section_falls_back_to_overview(self):
        response = self.client.get(reverse("demos:home"), {"view": "invalid"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Explore the demo")
