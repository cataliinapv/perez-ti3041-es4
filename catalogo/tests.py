from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class LoginViewTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff_user = user_model.objects.create_user(
            username="staff",
            password="secure-test-password",
            is_staff=True,
        )
        self.regular_user = user_model.objects.create_user(
            username="regular",
            password="secure-test-password",
        )

    def test_staff_user_can_log_in(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.staff_user.username, "password": "secure-test-password"},
        )

        self.assertRedirects(response, reverse("herramientas"))
        self.assertTrue(self.client.session["es_admin"])
        self.assertEqual(self.client.session["usuario"], self.staff_user.username)

    def test_non_staff_user_cannot_log_in_as_admin(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.regular_user.username, "password": "secure-test-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Credenciales inválidas")
        self.assertNotIn("es_admin", self.client.session)
