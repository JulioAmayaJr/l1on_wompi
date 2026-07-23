import hashlib
import hmac
import json
import pprint

from werkzeug.exceptions import Forbidden

from odoo import http
from odoo.exceptions import ValidationError
from odoo.http import request

from odoo.addons.payment.logging import get_payment_logger


_logger = get_payment_logger(__name__)


class WompiController(http.Controller):
    _return_url = '/payment/wompi/return'
    _webhook_url = '/payment/wompi/webhook'

    @http.route(_return_url, type='http', methods=['GET'], auth='public')
    def wompi_return_from_checkout(self, **data):
        _logger.info("Handling redirection from Wompi with data:\n%s", pprint.pformat(data))
        self._verify_and_process(data)
        return request.redirect('/payment/status')

    @http.route(_webhook_url, type='http', methods=['POST'], auth='public', csrf=False)
    def wompi_webhook(self):
        raw_body = request.httprequest.get_data()
        try:
            data = json.loads(raw_body)
        except ValueError:
            _logger.warning("Se recibió un webhook de Wompi con un cuerpo que no es JSON válido.")
            return request.make_json_response('')
        _logger.info("Notification received from Wompi with data:\n%s", pprint.pformat(data))

        tx_sudo = request.env['payment.transaction'].sudo()._search_by_reference('wompi', data)
        if tx_sudo:
            signature = request.httprequest.headers.get('wompi_hash')
            self._verify_signature(raw_body, signature, tx_sudo)
            self._verify_and_apply(tx_sudo, data.get('IdTransaccion'))
        return request.make_json_response('')

    @staticmethod
    def _verify_and_process(data):
        tx_sudo = request.env['payment.transaction'].sudo()._search_by_reference('wompi', data)
        if not tx_sudo:
            return
        WompiController._verify_and_apply(tx_sudo, data.get('idTransaccion'))

    @staticmethod
    def _verify_and_apply(tx_sudo, id_transaccion):
        if not id_transaccion:
            _logger.warning(
                "No se recibió idTransaccion para la transacción %s.", tx_sudo.reference
            )
            return
        try:
            verified_data = tx_sudo._send_api_request(
                'GET', f'TransaccionCompra/{id_transaccion}'
            )
        except ValidationError:
            _logger.exception(
                "No se pudo verificar contra el API de Wompi la transacción %s.", tx_sudo.reference
            )
        else:
            tx_sudo._process('wompi', verified_data)

    @staticmethod
    def _verify_signature(raw_body, received_signature, tx_sudo):
        if not received_signature:
            _logger.warning("Se recibió una notificación de Wompi sin encabezado wompi_hash.")
            raise Forbidden()

        secret = tx_sudo.provider_id.wompi_api_secret
        expected_signature = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(received_signature, expected_signature):
            _logger.warning("Se recibió una notificación de Wompi con una firma inválida.")
            raise Forbidden()
