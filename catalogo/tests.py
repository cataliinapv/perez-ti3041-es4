from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .models import Herramienta, PerfilCliente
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


class ClienteAuthAndDiscountTests(TestCase):
    def setUp(self):
        self.user_data = {
            "first_name": "Catalina",
            "last_name": "Pérez",
            "rut": "12.345.678-5",
            "email": "catalina@example.test",
            "username": "cliente-cata",
            "password1": "UnicaClave!2345",
            "password2": "UnicaClave!2345",
        }

    def test_registration_creates_customer_profile_and_logs_in(self):
        response = self.client.post(
            reverse("registro_cliente"),
            self.user_data,
        )

        self.assertRedirects(response, reverse("herramientas"))
        user = get_user_model().objects.get(username="cliente-cata")
        self.assertEqual(user.first_name, "Catalina")
        self.assertEqual(user.last_name, "Pérez")
        self.assertEqual(user.email, "catalina@example.test")
        self.assertFalse(user.is_staff)
        self.assertEqual(user.perfil_cliente.rut, "123456785")
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )
        self.assertNotIn("es_admin", self.client.session)

    def test_registration_rejects_invalid_rut(self):
        data = {**self.user_data, "rut": "12.345.678-4"}

        response = self.client.post(reverse("registro_cliente"), data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ingresa un RUT chileno válido.")
        self.assertFalse(
            get_user_model().objects.filter(username="cliente-cata").exists()
        )

    def test_registration_requires_name_surname_and_email(self):
        data = {
            **self.user_data,
            "first_name": "",
            "last_name": "",
            "email": "",
        }

        response = self.client.post(reverse("registro_cliente"), data)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].has_error("first_name"))
        self.assertTrue(response.context["form"].has_error("last_name"))
        self.assertTrue(response.context["form"].has_error("email"))
        self.assertFalse(
            get_user_model().objects.filter(username="cliente-cata").exists()
        )

    def test_customer_can_log_in_but_staff_cannot_use_customer_login(self):
        customer = get_user_model().objects.create_user(
            username="cliente",
            password="secure-test-password",
        )
        PerfilCliente.objects.create(user=customer, rut="123456785")

        response = self.client.post(
            reverse("login_cliente"),
            {"username": "cliente", "password": "secure-test-password"},
        )

        self.assertRedirects(response, reverse("herramientas"))
        self.assertNotIn("es_admin", self.client.session)

        self.client.logout()
        staff_user = get_user_model().objects.create_user(
            username="staff",
            password="secure-test-password",
            is_staff=True,
        )
        response = self.client.post(
            reverse("login_cliente"),
            {"username": staff_user.username, "password": "secure-test-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Credenciales de cliente inválidas")

    def test_customer_discount_applies_to_catalog_detail_cart_and_checkout(self):
        customer = get_user_model().objects.create_user(
            username="cliente-descuento",
            password="secure-test-password",
        )
        PerfilCliente.objects.create(user=customer, rut="98765433")
        Herramienta.objects.create(
            nombre="Taladro de prueba",
            categoria="Eléctrica",
            precio="10000.00",
            stock=8,
            marca="Demo",
        )
        self.client.force_login(customer)

        catalog_response = self.client.get(reverse("herramientas"))
        self.assertContains(catalog_response, "5% descuento cliente")
        self.assertContains(catalog_response, "$10000.00")
        self.assertContains(catalog_response, "$9500.00")

        detail_response = self.client.get(
            reverse("detalle_herramienta", args=[1])
        )
        self.assertContains(detail_response, "$8500.00")
        self.assertContains(detail_response, "$8075.00")

        session = self.client.session
        session["carrito"] = {"1": 2}
        session.save()
        cart_response = self.client.get(reverse("ver_carrito"))
        self.assertContains(cart_response, "$8075.00")
        self.assertContains(cart_response, "$16150.00")

        with patch("catalogo.views.guardar_herramientas"):
            checkout_response = self.client.get(reverse("confirmar_compra"))
        self.assertContains(checkout_response, "por $16150.00")
        self.assertContains(checkout_response, "5% de descuento para clientes")

    def test_anonymous_and_staff_users_do_not_receive_customer_discount(self):
        Herramienta.objects.create(
            nombre="Taladro de prueba",
            categoria="Eléctrica",
            precio="10000.00",
            stock=8,
            marca="Demo",
        )

        anonymous_response = self.client.get(reverse("herramientas"))
        self.assertContains(anonymous_response, "$10000.00")
        self.assertNotContains(anonymous_response, "5% descuento cliente")

        staff_user = get_user_model().objects.create_user(
            username="staff-price",
            password="secure-test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        staff_response = self.client.get(reverse("herramientas"))
        self.assertContains(staff_response, "$10000.00")
        self.assertNotContains(staff_response, "5% descuento cliente")


class SimpleJWTEndpointTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="token-user",
            password="secure-test-password",
        )

    def test_obtain_token_pair(self):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": self.user.username, "password": "secure-test-password"},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())
        self.assertIn("refresh", response.json())
        access_token = AccessToken(response.json()["access"])
        refresh_token = RefreshToken(response.json()["refresh"])
        self.assertEqual(access_token["exp"] - access_token["iat"], 5 * 60)
        self.assertEqual(refresh_token["exp"] - refresh_token["iat"], 24 * 60 * 60)

    def test_superuser_can_obtain_token_and_create_product(self):
        superuser = get_user_model().objects.create_superuser(
            username="root-api-test",
            email="root-api-test@example.test",
            password="secure-test-password",
        )

        token_response = self.client.post(
            reverse("token_obtain_pair"),
            {
                "username": superuser.username,
                "password": "secure-test-password",
            },
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(token_response.status_code, 200)
        access_token = token_response.json()["access"]
        response = self.client.post(
            reverse("producto-list"),
            {
                "nombre": "Producto de prueba",
                "categoria": "Herramientas manuales",
                "precio": "12000.00",
                "stock": 5,
                "marca": "Prueba",
            },
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            HTTP_AUTHORIZATION="Bearer " + access_token,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertTrue(
            Herramienta.objects.filter(nombre="Producto de prueba").exists()
        )

    def test_refresh_access_token(self):
        token_response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": self.user.username, "password": "secure-test-password"},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )

        response = self.client.post(
            reverse("token_refresh"),
            {"refresh": token_response.json()["refresh"]},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())
        self.assertIn("refresh", response.json())

        old_token_response = self.client.post(
            reverse("token_refresh"),
            {"refresh": token_response.json()["refresh"]},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(old_token_response.status_code, 401)

    def test_blacklist_revokes_refresh_token(self):
        token_response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": self.user.username, "password": "secure-test-password"},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )
        refresh_token = token_response.json()["refresh"]

        response = self.client.post(
            reverse("token_blacklist"),
            {"refresh": refresh_token},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)

        refresh_response = self.client.post(
            reverse("token_refresh"),
            {"refresh": refresh_token},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(refresh_response.status_code, 401)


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
        self.user = get_user_model().objects.create_user(
            username="api-user",
            password="secure-test-password",
        )
        self.producto = Herramienta.objects.create(
            nombre="Taladro",
            categoria="Herramientas eléctricas",
            precio="45990.00",
            stock=8,
            marca="Demo",
        )

    def jwt_headers(self):
        token = AccessToken.for_user(self.user)
        return {"HTTP_AUTHORIZATION": "Bearer " + str(token)}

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

    def test_create_product_returns_201(self):
        response = self.client.post(
            reverse("producto-list"),
            {
                "nombre": "Sierra",
                "categoria": "Herramientas eléctricas",
                "precio": "79990.00",
                "stock": 4,
                "marca": "Demo",
            },
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertTrue(
            Herramienta.objects.filter(nombre="Sierra").exists()
        )

    def test_put_updates_product_and_returns_200(self):
        response = self.client.put(
            reverse("producto-detail", args=[self.producto.pk]),
            {
                "nombre": "Taladro actualizado",
                "categoria": "Herramientas eléctricas",
                "precio": "49990.00",
                "stock": 6,
                "marca": "Demo",
            },
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.nombre, "Taladro actualizado")

    def test_patch_updates_partial_product(self):
        response = self.client.patch(
            reverse("producto-detail", args=[self.producto.pk]),
            {"stock": 3},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 200)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_delete_product_returns_204(self):
        response = self.client.delete(
            reverse("producto-detail", args=[self.producto.pk]),
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            Herramienta.objects.filter(pk=self.producto.pk).exists()
        )

    def test_create_with_invalid_data_returns_400(self):
        response = self.client.post(
            reverse("producto-list"),
            {"nombre": "Incompleto"},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 400)

    def test_create_with_negative_stock_returns_400(self):
        response = self.client.post(
            reverse("producto-list"),
            {
                "nombre": "Sierra",
                "categoria": "Herramientas eléctricas",
                "precio": "79990.00",
                "stock": -1,
                "marca": "Demo",
            },
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("stock", response.json())
        self.assertFalse(Herramienta.objects.filter(nombre="Sierra").exists())

    def test_patch_with_negative_price_returns_400(self):
        response = self.client.patch(
            reverse("producto-detail", args=[self.producto.pk]),
            {"precio": "-1.00"},
            content_type="application/json",
            HTTP_ACCEPT="application/json",
            **self.jwt_headers(),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("precio", response.json())
        self.producto.refresh_from_db()
        self.assertEqual(str(self.producto.precio), "45990.00")

    def test_write_requests_require_a_valid_jwt(self):
        responses = [
            self.client.post(
                reverse("producto-list"),
                {},
                content_type="application/json",
            ),
            self.client.patch(
                reverse("producto-detail", args=[self.producto.pk]),
                {"stock": 2},
                content_type="application/json",
            ),
            self.client.delete(
                reverse("producto-detail", args=[self.producto.pk]),
            ),
        ]

        for response in responses:
            self.assertEqual(response.status_code, 401)

    def test_invalid_jwt_returns_401_for_write_request(self):
        response = self.client.post(
            reverse("producto-list"),
            {},
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer invalid",
        )

        self.assertEqual(response.status_code, 401)


class ReportExcelTests(TestCase):
    def setUp(self):
        session = self.client.session
        session["es_admin"] = True
        session.save()

    def test_category_report_exports_xlsx_data(self):
        Herramienta.objects.create(
            nombre="Herramienta A",
            categoria="Medición",
            precio="10000.00",
            stock=5,
            marca="Prueba",
        )
        Herramienta.objects.create(
            nombre="Herramienta B",
            categoria="Medición",
            precio="20000.00",
            stock=7,
            marca="Prueba",
        )
        Herramienta.objects.create(
            nombre="Categoría de texto",
            categoria="=1+1",
            precio="1000.00",
            stock=1,
            marca="Prueba",
        )

        response = self.client.get(reverse("exportar_reporte_categoria"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertIn("reporte_categoria.xlsx", response["Content-Disposition"])

        hoja = load_workbook(BytesIO(response.content), data_only=True).active
        self.assertEqual(
            tuple(celda.value for celda in hoja[1]),
            ("Categoría", "Cantidad", "Promedio precio"),
        )
        fila = next(
            fila for fila in hoja.iter_rows(min_row=2, values_only=True)
            if fila[0] == "Medición"
        )
        self.assertEqual(fila[1], 2)
        self.assertEqual(float(fila[2]), 15000)
        celda_texto = next(
            celda
            for fila in hoja.iter_rows(min_row=2)
            for celda in fila
            if celda.value == "=1+1"
        )
        self.assertEqual(celda_texto.data_type, "s")

    def test_stock_report_exports_only_critical_stock(self):
        Herramienta.objects.create(
            nombre="Stock crítico",
            categoria="Manual",
            precio="10000.00",
            stock=3,
            marca="Prueba",
        )
        Herramienta.objects.create(
            nombre="Stock suficiente",
            categoria="Manual",
            precio="10000.00",
            stock=10,
            marca="Prueba",
        )

        response = self.client.get(reverse("exportar_reporte_stock"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("reporte_stock.xlsx", response["Content-Disposition"])
        hoja = load_workbook(BytesIO(response.content), data_only=True).active
        self.assertEqual(
            tuple(celda.value for celda in hoja[1]),
            ("Nombre", "Stock"),
        )
        filas = list(hoja.iter_rows(min_row=2, values_only=True))
        self.assertEqual(filas, [("Stock crítico", 3)])

    def test_report_exports_require_admin_session(self):
        self.client.session.flush()

        for route_name in ("exportar_reporte_categoria", "exportar_reporte_stock"):
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))
                self.assertRedirects(response, reverse("login"))

    def test_report_pages_link_to_excel_downloads(self):
        routes = (
            ("reporte_categoria", "exportar_reporte_categoria"),
            ("reporte_stock", "exportar_reporte_stock"),
        )
        for report_route, export_route in routes:
            with self.subTest(report=report_route):
                response = self.client.get(reverse(report_route))
                self.assertContains(response, reverse(export_route))


class HerramientaImageTests(TestCase):
    def test_catalogue_shows_existing_photos_for_tools(self):
        Herramienta.objects.create(
            nombre="Taladro eléctrico",
            categoria="Eléctrica",
            precio="45990.00",
            stock=10,
            marca="Bosch",
        )
        Herramienta.objects.create(
            nombre="Llave dinamométrica",
            categoria="Manual",
            precio="35900.00",
            stock=8,
            marca="Truper",
        )

        response = self.client.get(reverse("herramientas"))

        self.assertContains(
            response,
            'src="/static/img/22.jpg" alt="Taladro eléctrico"',
        )
        self.assertContains(
            response,
            'src="/static/img/5.jpg" alt="Llave dinamométrica"',
        )
