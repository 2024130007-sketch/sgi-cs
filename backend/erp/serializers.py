from .models import EquivalenciaAlmacenERP, EquivalenciaProveedorERP
from rest_framework import serializers
from .models import ColaERP, EquivalenciaERP

class EquivalenciaSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source="producto.nombre", read_only=True)

    class Meta:
        model = EquivalenciaERP
        fields = ["id", "producto", "nombre", "codigo_erp", "unidad_erp"]

class ColaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ColaERP
        fields = ["id", "tipo", "payload", "estado", "intentos", "proximo_intento", "ultimo_error", "creado"]


class EquivalenciaAlmacenSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source="almacen.nombre", read_only=True)

    class Meta:
        model = EquivalenciaAlmacenERP
        fields = ["id", "almacen", "nombre", "codigo_erp"]


class EquivalenciaProveedorSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source="proveedor.razon_social", read_only=True)

    class Meta:
        model = EquivalenciaProveedorERP
        fields = ["id", "proveedor", "nombre", "codigo_erp"]
