from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Herramienta
from .serializers import HerramientaSerializer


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


class HerramientaSerializerTests(TestCase):
    def test_serializes_model_fields(self):
        herramienta = Herramienta.objects.create(
            nombre="Taladro",
            categoria="Herramientas eléctricas",
            precio="45990.00",
            stock=8,
            marca="Demo",
        )

        data = HerramientaSerializer(herramienta).data

        self.assertEqual(
            set(data),
            {"id", "nombre", "categoria", "precio", "stock", "marca"},
        )
        self.assertEqual(data["id"], herramienta.id)
        self.assertEqual(data["precio"], "45990.00")


class ProductoApiTests(TestCase):
    def setUp(self):
        self.producto = Herramienta.objects.create(
            nombre="Taladro",
            categoria="Herramientas eléctricas",
            precio="45990.00",
            stock=8,
            marca="Demo",
        )

    def test_list_products_returns_json_with_all_products(self):
        Herramienta.objects.create(
            nombre="Martillo",
            categoria="Herramientas manuales",
            precio="12990.00",
            stock=12,
            marca="Demo",
        )

        response = self.client.get(
            reverse("producto-list"),
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(len(response.json()), 2)

    def test_product_detail_returns_json(self):
        response = self.client.get(
            reverse("producto-detail", args=[self.producto.pk]),
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["id"], self.producto.pk)

    def test_missing_product_returns_404(self):
        response = self.client.get(
            reverse("producto-detail", args=[0]),
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response["Content-Type"], "application/json")
