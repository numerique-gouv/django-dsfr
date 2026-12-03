from django.conf import settings
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import translation


from dsfr.models import DsfrConfig


class DsfrConfigTestCase(TestCase):
    def setUp(self) -> None:
        DsfrConfig.objects.create(language="fr", site_title="Titre du site")

    def test_config_is_created(self) -> None:
        test_item = DsfrConfig.objects.first()
        self.assertEqual(test_item.site_title, "Titre du site")

    def test_config_is_unique_per_language(self) -> None:
        with self.assertRaises(IntegrityError):
            DsfrConfig.objects.create(language="fr")


class ContextProcessorTestCase(TestCase):
    def setUp(self) -> None:
        self.client = Client()

    def tearDown(self) -> None:
        translation.activate(settings.LANGUAGE_CODE)

    def test_config_is_none_if_not_created_yet(self) -> None:
        response = self.client.get(reverse("index"))
        self.assertEqual(response.context["SITE_CONFIG"], None)

    def test_config_is_available_to_templates(self) -> None:
        DsfrConfig.objects.create(language="fr", site_title="Titre du site")

        response = self.client.get(reverse("index"))
        self.assertEqual(response.context["SITE_CONFIG"].site_title, "Titre du site")

    def test_config_matches_the_selected_language(self) -> None:
        DsfrConfig.objects.create(language="fr", site_title="Titre du site")
        DsfrConfig.objects.create(language="en", site_title="Site title")

        response = self.client.get(reverse("index"), headers={"accept-language": "fr"})

        self.assertEqual(response.context["SITE_CONFIG"].site_title, "Titre du site")
        self.assertInHTML(
            "<title>Accueil — Titre du site</title>", response.content.decode()
        )

        response = self.client.get(reverse("index"), headers={"accept-language": "en"})
        self.assertEqual(response.context["SITE_CONFIG"].site_title, "Site title")
        self.assertInHTML(
            "<title>Home page — Site title</title>", response.content.decode()
        )

    def test_config_fallbacks_to_first_if_language_is_not_set(self) -> None:
        DsfrConfig.objects.create(language="fr", site_title="Titre du site")

        response = self.client.get(reverse("index"), headers={"accept-language": "en"})
        self.assertEqual(response.context["SITE_CONFIG"].site_title, "Titre du site")
