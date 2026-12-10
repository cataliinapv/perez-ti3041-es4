import re
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction

from .models import Herramienta
from .models import ConsultaCliente, PerfilCliente


class RegistroClienteForm(UserCreationForm):
    rut = forms.CharField(
        label="RUT",
        max_length=12,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("first_name", "last_name", "rut", "email", "username")
        labels = {
            "first_name": "Nombre",
            "last_name": "Apellido",
            "email": "Correo electrónico",
            "username": "Nombre de usuario",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "username": forms.TextInput(attrs={"autocomplete": "username"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ("first_name", "last_name", "email"):
            self.fields[field_name].required = True

    def clean_rut(self):
        rut = re.sub(r"[.\-\s]", "", self.cleaned_data["rut"]).upper()
        if not re.fullmatch(r"\d{1,8}[0-9K]", rut):
            raise forms.ValidationError("Ingresa un RUT chileno válido.")

        cuerpo, digito = rut[:-1], rut[-1]
        suma = sum(
            int(numero) * (indice % 6 + 2)
            for indice, numero in enumerate(reversed(cuerpo))
        )
        resto = 11 - suma % 11
        verificador = "0" if resto == 11 else "K" if resto == 10 else str(resto)
        if digito != verificador:
            raise forms.ValidationError("Ingresa un RUT chileno válido.")
        if PerfilCliente.objects.filter(rut=rut).exists():
            raise forms.ValidationError("Ya existe una cuenta con ese RUT.")
        return rut

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"].strip()
        user.is_staff = False
        user.is_superuser = False

        if commit:
            with transaction.atomic():
                user.save()
                PerfilCliente.objects.create(
                    user=user,
                    rut=self.cleaned_data["rut"],
                )
        return user

class HerramientaForm(forms.ModelForm):
    class Meta:
        model = Herramienta
        fields = ['nombre', 'categoria', 'precio', 'stock', 'marca']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'categoria': forms.TextInput(attrs={'class': 'form-control'}),
            'precio': forms.NumberInput(attrs={'class': 'form-control'}),
            'stock': forms.NumberInput(attrs={'class': 'form-control'}),
            'marca': forms.TextInput(attrs={'class': 'form-control'}),
        }

class ConsultaClienteForm(forms.ModelForm):

    class Meta:
        model = ConsultaCliente
        fields = [
            "nombre",
            "correo",
            "mensaje",
            "producto_interes"
        ]

    def clean_mensaje(self):
        mensaje = self.cleaned_data["mensaje"]

        if len(mensaje) < 10:
            raise forms.ValidationError(
                "El mensaje debe tener al menos 10 caracteres"
            )

        return mensaje