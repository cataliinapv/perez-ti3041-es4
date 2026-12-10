from django.db import models
from django.conf import settings

class Herramienta(models.Model):
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=50)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField()
    marca = models.CharField(max_length=50)

    def __str__(self):
        return self.nombre

class PerfilCliente(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil_cliente",
    )
    rut = models.CharField(max_length=9, unique=True)

    def __str__(self):
        return self.user.get_username()

class ConsultaCliente(models.Model):
    nombre = models.CharField(max_length=100)
    correo = models.EmailField()
    mensaje = models.TextField()
    producto_interes = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre
