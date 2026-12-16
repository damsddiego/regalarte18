# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..models.app_realtime import SngAppRealtime, TIPO_CLIENTE, TIPO_CLIENTE_FUSIONADO, TIPO_LISTA


@tagged("post_install", "-at_install")
class TestAvisosApp(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.usd = cls.env.ref("base.USD")
        cls.lista_crc = cls.env["product.pricelist"].create({"name": "Prueba CRC"})
        cls.lista_usd = cls.env["product.pricelist"].create(
            {"name": "Prueba USD", "currency_id": cls.usd.id}
        )
        cls.cliente = cls.env["res.partner"].create({"name": "Cliente app", "customer_rank": 1})

    def _capturar(self):
        enviados = []

        def falso(this, tipo, payload):
            enviados.append((tipo, payload))

        return enviados, patch.object(SngAppRealtime, "_avisar", falso)

    def _cerrar_operacion(self):
        """Los avisos se envían en el precommit de la transacción."""
        self.env.cr.precommit.run()

    def test_cambio_de_lista_del_cliente_avisa(self):
        enviados, parche = self._capturar()
        with parche:
            self.cliente.property_product_pricelist = self.lista_usd
            self._cerrar_operacion()
        # Un solo aviso aunque Odoo 18 escriba también specific_property_product_pricelist.
        self.assertEqual([t for t, _ in enviados], [TIPO_CLIENTE])
        self.assertEqual(enviados[0][1]["partner_ids"], [self.cliente.id])
        self.assertIn("property_product_pricelist", enviados[0][1]["campos"])

    def test_cambio_irrelevante_no_avisa(self):
        enviados, parche = self._capturar()
        with parche:
            self.cliente.phone = "8888-8888"
            self._cerrar_operacion()
        self.assertFalse(enviados)

    def test_archivar_cliente_avisa(self):
        enviados, parche = self._capturar()
        with parche:
            self.cliente.active = False
            self._cerrar_operacion()
        self.assertEqual(enviados[0][0], TIPO_CLIENTE)
        self.assertIn("active", enviados[0][1]["campos"])

    def test_eliminar_cliente_avisa_fusionado(self):
        otro = self.env["res.partner"].create({"name": "Borrable"})
        enviados, parche = self._capturar()
        with parche:
            otro.unlink()
            self._cerrar_operacion()
        self.assertEqual(enviados[-1][0], TIPO_CLIENTE_FUSIONADO)
        self.assertEqual(enviados[-1][1]["partner_ids"], [otro.id])

    def test_cambio_de_moneda_de_lista_avisa(self):
        enviados, parche = self._capturar()
        with parche:
            self.lista_crc.currency_id = self.usd
            self._cerrar_operacion()
        self.assertEqual(enviados[0][0], TIPO_LISTA)
        self.assertEqual(enviados[0][1]["pricelist_ids"], [self.lista_crc.id])

    def test_reglas_de_lista_avisan(self):
        enviados, parche = self._capturar()
        with parche:
            item = self.env["product.pricelist.item"].create(
                {"pricelist_id": self.lista_usd.id, "compute_price": "percentage", "percent_price": 5}
            )
            item.percent_price = 10
            item.unlink()
            self._cerrar_operacion()
        # Crear, editar y borrar en la misma operación → un solo aviso.
        self.assertEqual([t for t, _ in enviados], [TIPO_LISTA])
        self.assertEqual(enviados[0][1]["pricelist_ids"], [self.lista_usd.id])

    def test_varios_clientes_en_una_operacion_un_solo_aviso(self):
        otro = self.env["res.partner"].create({"name": "Otro cliente app", "customer_rank": 1})
        enviados, parche = self._capturar()
        with parche:
            (self.cliente | otro).write({"credit_blocking": 1000})
            self.cliente.active = False
            self._cerrar_operacion()
        self.assertEqual([t for t, _ in enviados], [TIPO_CLIENTE])
        self.assertEqual(enviados[0][1]["partner_ids"], sorted([self.cliente.id, otro.id]))
        self.assertEqual(enviados[0][1]["campos"], ["active", "credit_blocking"])

    def test_sin_commit_no_se_avisa(self):
        enviados, parche = self._capturar()
        with parche:
            self.cliente.active = False
            self.env.cr.precommit.clear()
        self.assertFalse(enviados)

    def test_canal_solo_para_usuarios_internos(self):
        canales = self.env["ir.websocket"]._build_bus_channel_list([])
        self.assertIn("regalarte_app", canales)
        portal = self.env["res.users"].create(
            {"name": "Portal", "login": "portal_app_rt", "groups_id": [(6, 0, [self.env.ref("base.group_portal").id])]}
        )
        canales_portal = self.env["ir.websocket"].with_user(portal)._build_bus_channel_list(["regalarte_app"])
        self.assertNotIn("regalarte_app", canales_portal)
