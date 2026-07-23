from datetime import timedelta

import requests

from odoo import _, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.urls import urljoin as url_join

from odoo.addons.payment.logging import get_payment_logger


_logger = get_payment_logger(__name__)

WOMPI_TOKEN_URL = 'https://id.wompi.sv/connect/token'
WOMPI_API_URL = 'https://api.wompi.sv/'
WOMPI_TOKEN_SAFETY_MARGIN = 60


class PaymentProvider(models.Model):
    _inherit = 'payment.provider'

    code = fields.Selection(
        selection_add=[('wompi', "Wompi")], ondelete={'wompi': 'set default'}
    )
    wompi_app_id = fields.Char(
        string="App ID",
        help="El Client ID de la aplicación registrada en el panel de Wompi.",
        required_if_provider='wompi',
        copy=False,
    )
    wompi_api_secret = fields.Char(
        string="API Secret",
        help="El Client Secret de la aplicación registrada en el panel de Wompi.",
        required_if_provider='wompi',
        copy=False,
        groups='base.group_system',
    )
    wompi_access_token = fields.Char(
        string="Token de acceso Wompi",
        copy=False,
        groups='base.group_system',
    )
    wompi_access_token_expiry = fields.Datetime(
        string="Vencimiento del token Wompi",
        copy=False,
        groups='base.group_system',
    )

    # === COMPUTE METHODS === #

    def _get_supported_currencies(self):
        supported_currencies = super()._get_supported_currencies()
        if self.code == 'wompi':
            supported_currencies = supported_currencies.filtered(lambda c: c.name == 'USD')
        return supported_currencies

    # === CRUD METHODS === #

    def _get_default_payment_method_codes(self):
        self.ensure_one()
        if self.code != 'wompi':
            return super()._get_default_payment_method_codes()
        return {'card'}

    # === BUSINESS METHODS === #

    def _wompi_get_access_token(self):
        self.ensure_one()
        now = fields.Datetime.now()
        if (
            self.wompi_access_token
            and self.wompi_access_token_expiry
            and self.wompi_access_token_expiry > now
        ):
            return self.wompi_access_token

        try:
            response = requests.post(
                WOMPI_TOKEN_URL,
                data={
                    'grant_type': 'client_credentials',
                    'audience': 'wompi_api',
                    'client_id': self.wompi_app_id,
                    'client_secret': self.wompi_api_secret,
                },
                timeout=10,
            )
            response.raise_for_status()
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            raise ValidationError(
                _("No se pudo establecer conexión con el servicio de autenticación de Wompi.")
            )
        except requests.exceptions.HTTPError:
            raise ValidationError(
                _("Wompi rechazó la solicitud de autenticación. Verifique el App ID y el API "
                  "Secret configurados.")
            )

        token_data = response.json()
        self.sudo().write({
            'wompi_access_token': token_data['access_token'],
            'wompi_access_token_expiry': now + timedelta(
                seconds=token_data['expires_in'] - WOMPI_TOKEN_SAFETY_MARGIN
            ),
        })
        return token_data['access_token']

    # === REQUEST HELPERS === #

    def _build_request_url(self, endpoint, **kwargs):
        if self.code != 'wompi':
            return super()._build_request_url(endpoint, **kwargs)
        return url_join(WOMPI_API_URL, endpoint)

    def _build_request_headers(self, method, endpoint, payload, **kwargs):
        if self.code != 'wompi':
            return super()._build_request_headers(method, endpoint, payload, **kwargs)
        return {'Authorization': f'Bearer {self._wompi_get_access_token()}'}

    def _parse_response_error(self, response):
        if self.code != 'wompi':
            return super()._parse_response_error(response)
        try:
            error_data = response.json()
        except ValueError:
            return response.text
        mensajes = error_data.get('mensajes')
        if mensajes:
            return ' '.join(mensajes)
        return error_data.get('servicioError') or response.text
