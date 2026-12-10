from django.contrib import admin

from .models import Herramienta
from .models import ConsultaCliente

admin.site.site_header = "Taller Norte | Administración"
admin.site.site_title = "Administración de Taller Norte"
admin.site.index_title = "Gestión del catálogo"


@admin.register(Herramienta)
class HerramientaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "categoria", "precio", "stock", "marca")
    search_fields = ("nombre", "marca")
    list_filter = ("categoria", "marca")


@admin.register(ConsultaCliente)
class ConsultaClienteAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "correo",
        "producto_interes",
        "fecha"
    )

    search_fields = (
        "nombre",
        "correo"
    )
