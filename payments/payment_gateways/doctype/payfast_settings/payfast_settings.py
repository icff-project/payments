"""PayFast Payment Gateway Controller.

Implements the Frappe Payments gateway interface:
- validate() — registers PayFast in the Payment Gateway registry
- validate_transaction_currency() — ensures ZAR
- get_payment_url() — returns URL to redirect user to PayFast checkout
"""

from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.integrations.utils import create_request_log
from frappe.model.document import Document
from frappe.utils import call_hook_method, get_url

from payments.utils import create_payment_gateway


class PayFastSettings(Document):
    supported_currencies = ("ZAR",)

    def validate(self):
        create_payment_gateway("PayFast")
        call_hook_method("payment_gateway_enabled", gateway="PayFast")

    def validate_transaction_currency(self, currency):
        if currency not in self.supported_currencies:
            frappe.throw(
                _("PayFast does not support transactions in currency '{0}'").format(currency)
            )

    def get_payment_url(self, **kwargs):
        integration_request = create_request_log(kwargs, service_name="PayFast")
        return get_url(f"./payfast_checkout?token={integration_request.name}")

    def get_process_url(self):
        if self.process_url:
            return self.process_url
        if self.sandbox_mode:
            return "https://sandbox.payfast.co.za/eng/process"
        return "https://www.payfast.co.za/eng/process"

    def get_notify_url(self):
        return self.notify_url or get_url(
            "/api/method/icff_payfast.api.gateway.handle_itn"
        )

    def get_return_url(self, reference_doctype=None, reference_docname=None):
        """Configured return URL, else the payments app's /payment-success page.

        /payment-success renders the reference document and 500s without it, so
        the default carries doctype/docname when the caller knows them.
        """
        if self.return_url:
            return self.return_url
        if reference_doctype and reference_docname:
            query = urlencode({"doctype": reference_doctype, "docname": reference_docname})
            return get_url(f"/payment-success?{query}")
        return get_url("/payment-success")

    def get_cancel_url(self, token=None):
        """Configured cancel URL, else the payments app's /payment-cancel page.

        The default used to be /payment-cancelled, a route no installed app ships,
        so a cancelled buyer landed on a 404 (icff_payfast#43). /payment-cancel
        marks the Integration Request named by ``token`` Cancelled.
        """
        if self.cancel_url:
            return self.cancel_url
        if token:
            return get_url(f"/payment-cancel?{urlencode({'token': token})}")
        return get_url("/payment-cancel")

    def get_passphrase(self):
        try:
            return self.get_password("passphrase") or ""
        except Exception:
            frappe.log_error("PayFast: failed to read passphrase")
            return ""
