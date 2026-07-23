from odoo import _, api, models
from odoo.exceptions import ValidationError
from odoo.tools.urls import urljoin as url_join

from odoo.addons.payment.logging import get_payment_logger
from odoo.addons.payment_wompi.controllers.main import WompiController


_logger = get_payment_logger(__name__)


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    def _get_specific_rendering_values(self, processing_values):
        res = super()._get_specific_rendering_values(processing_values)
        if self.provider_code != 'wompi':
            return res

        base_url = self.provider_id.get_base_url()
        payload = {
            'identificadorEnlaceComercio': self.reference,
            'monto': self.amount,
            'nombreProducto': self.reference,
            'formaPago': {
                'permitirTarjetaCreditoDebido': True,
            },
            'configuracion': {
                'urlRedirect': url_join(base_url, WompiController._return_url),
                'urlWebhook': url_join(base_url, WompiController._webhook_url),
            },
        }
        try:
            enlace_data = self._send_api_request('POST', 'EnlacePago', json=payload)
        except ValidationError as error:
            self._set_error(str(error))
            return {}

        self.provider_reference = str(enlace_data['idEnlace'])
        return {'api_url': enlace_data['urlEnlace']}

    @api.model
    def _extract_reference(self, provider_code, payment_data):
        if provider_code != 'wompi':
            return super()._extract_reference(provider_code, payment_data)
        enlace_pago = payment_data.get('EnlacePago')
        if enlace_pago:
            return enlace_pago.get('IdentificadorEnlaceComercio')
        return payment_data.get('identificadorEnlaceComercio')

    def _extract_amount_data(self, payment_data):
        if self.provider_code != 'wompi':
            return super()._extract_amount_data(payment_data)
        amount = payment_data.get('monto')
        if amount is None:
            return None
        return {'amount': float(amount), 'currency_code': 'USD'}

    def _apply_updates(self, payment_data):
        if self.provider_code != 'wompi':
            return super()._apply_updates(payment_data)

        self.provider_reference = payment_data.get('idTransaccion') or self.provider_reference

        if payment_data.get('esAprobada'):
            self._set_done()
        else:
            mensaje = payment_data.get('mensaje') or _("Transacción rechazada por Wompi.")
            self._set_error(mensaje)
