from datetime import date, datetime, timezone
import decimal
from decimal import Decimal
import drafthorse.models
from drafthorse.models.accounting import *
from drafthorse.models.document import Document
from drafthorse.models.note import IncludedNote
from drafthorse.models.party import *
from drafthorse.models.payment import *
from drafthorse.models.product import (
    ProductCharacteristic,
    ProductClassification,
    ProductInstance,
    ReferencedProduct,
)
from drafthorse.models.references import (
    AdditionalReferencedDocument,
    InvoiceReferencedDocument,
    LineAdditionalReferencedDocument,
)
from drafthorse.models.trade import AdvancePayment, IncludedTradeTax, LogisticsServiceCharge
from drafthorse.models.tradelines import *

import enum
import logging
import math
import json
import os

from invoicer.generator import InvoiceGenerator
from invoicer.creator import InvoiceCreator
from invoicer.validator import InvoiceValidator
from invoicer.util import *



CONFIG_DEFAULT = {
    "data": {
        "trade": {
            "agreement": {
                "seller": {
                    "name": "Doe Inc.",
                    "legal_organization": {
                        "id": "HRB 1234567"
                    },
                    "contact": {
                        "person_name": "John Doe",
                        "telephone": {
                            "number": "+1-555-1234"
                        },
                        "email": {
                            "address": "j.doe@example.com"
                        }
                    },
                    "address": {
                        "line_one": "Example Ave 4",
                        "postcode": "1234567",
                        "city_name": "Exampleton",
                        "country_id": "US"
                    },
                    "electronic_address": {
                        "uri_ID": {
                            "is_tuple": True,
                            "values": [ "EM", "j.doe@example.com" ]
                        }
                    },
                    "tax_registrations": [
                        {
                            "id": {
                                "is_tuple": True,
                                "values": [
                                    "VA",
                                    "DE000000000"
                                ]
                            }
                        }
                    ]
                }
            },
            "settlement": {
                "currency_code": "EUR",
                "payment_means": [{
                    "type_code": "58",
                    "information": [
                        "SEPA credit transfer"
                    ],
                    "payee_account": {
                        "iban": "DE75512108001245126199",
                        "account_name": "Doe Inc."
                    }
                }]
            }
        }
    },
    "settings": {
        "template_for_page": {
            "*": "examples/templates/template.svg",
            "1": "examples/templates/template-first-page.svg"
        },
        "generator": "rsvgconvert",
        "rowcount_per_page": {
            "*": {
                "w_footer": 12,
                "wo_footer": 19
            },
            "1": {
                "w_footer": 6,
                "wo_footer": 10
            }
        },
        "date_format": "%d.%m.%Y",
        "precision": 2
    }
}


class Invoicer():
    """generate an invoice using json input and template"""

    # paths to elements that hold datetime() objects
    DATE_PATHS = [
        # -- header --------------------------------------------------------
        "header.issue_date_time",                                        # BT-2  invoice issue date (BASIC)
        "header.effective_period.complete",                              # contractual due date (EXTENDED)

        # -- trade.agreement (document level references) -------------------
        "trade.agreement.seller_order.issue_date_time",                  # BT-14 sales order ref. date (COMFORT)
        "trade.agreement.buyer_order.issue_date_time",                   # BT-13 purchase order ref. date (BASIC)
        "trade.agreement.customer_order.issue_date_time",                # ultimate customer order ref. date (COMFORT)
        "trade.agreement.contract.issue_date_time",                      # BT-12 contract reference date (COMFORT)
        "trade.agreement.additional_references.issue_date_time",         # BG-24 supporting document date (COMFORT)

        # -- trade.delivery --------------------------------------------------
        "trade.delivery.event.occurrence",                               # BT-72 actual delivery date (BASIC)
        "trade.delivery.despatch_advice.issue_date_time",                # despatch advice date (COMFORT)
        "trade.delivery.delivery_note.issue_date_time",                  # delivery note date (EXTENDED)
        "trade.delivery.receiving_advice.issue_date_time",               # receiving advice date (COMFORT)

        # -- trade.items (line level) ----------------------------------------
        "trade.items.agreement.buyer_order.issue_date_time",             # line level order ref. date (EXTENDED)
        "trade.items.agreement.contract.issue_date_time",                # line level contract ref. date (EXTENDED)
        "trade.items.agreement.customer_order.issue_date_time",          # line level cust. order ref. date (EXTENDED)
        "trade.items.agreement.additional_references.issue_date_time",   # line level supporting doc date (COMFORT)
        "trade.items.delivery.event.occurrence",                         # line level actual delivery date (EXTENDED)
        "trade.items.delivery.despatch_advice.issue_date_time",          # line level despatch advice date (EXTENDED)
        "trade.items.delivery.delivery_note.issue_date_time",            # line level delivery note date (EXTENDED)
        "trade.items.delivery.receiving_advice.issue_date_time",         # line level receiving advice date (EXTENDED)
        "trade.items.settlement.period.start",                           # BT-134 invoice line period start (COMFORT)
        "trade.items.settlement.period.end",                             # BT-135 invoice line period end (COMFORT)
        "trade.items.settlement.invoice_referenced_document.issue_date_time",  # line preceding invoice date (EXTENDED)

        # -- trade.settlement --------------------------------------------------
        "trade.settlement.period.start",                                 # BT-73  invoicing period start (BASIC)
        "trade.settlement.period.end",                                   # BT-74  invoicing period end (BASIC)
        "trade.settlement.terms.due",                                    # BT-9   payment due date (COMFORT)
        "trade.settlement.terms.penalty_terms.basis_date_time",          # payment penalty basis date (EXTENDED)
        "trade.settlement.terms.discount_terms.basis_date_time",         # payment discount basis date (EXTENDED)
        "trade.settlement.invoice_currency.date_time_string",            # BT currency exchange rate date (EXTENDED)
        "trade.settlement.invoice_referenced_document.issue_date_time",  # BT-25 preceding invoice date (BASIC)
        "trade.settlement.advance_payment.received_date",                # advance payment received date (EXTENDED)
        "trade.settlement.trade_tax.tax_point_date",                     # BT-7/8 VAT point date (COMFORT)
    ]


    # certain paths need to be converted to drafthorse objects
    # (sorted by path length, so evaluation is inside out)
    DRAFTHORSE_CLASSES = sorted([
            [ "IncludedNote", "header.notes" ],
            [ "LineItem", "trade.items" ],
            [ "TaxRegistration", "trade.agreement.buyer.tax_registrations" ],
            [ "TaxRegistration", "trade.agreement.seller.tax_registrations" ],
            [ "TaxRegistration", "trade.settlement.payee.tax_registrations" ],
            [ "TaxRegistration", "trade.settlement.payer.tax_registrations" ],
            [ "PaymentTerms", "trade.settlement.terms" ],
            [ "BillingSpecifiedPeriod", "trade.settlement.period" ],
            [ "ApplicableTradeTax", "trade.settlement.trade_tax" ],
            [ "EmailURI", "trade.agreement.seller.contact.email" ],
            [ "EmailURI", "trade.agreement.buyer.contact.email" ],
            [ "PhoneNumber", "trade.agreement.seller.contact.telephone" ],
            [ "PhoneNumber", "trade.agreement.buyer.contact.telephone" ],
            [ "LegalOrganization", "trade.agreement.seller.legal_organization" ],
            [ "LegalOrganization", "trade.agreement.buyer.legal_organization" ],
            [ "PaymentMeans", "trade.settlement.payment_means" ],
            [ "FinancialCard", "trade.settlement.payment_means.financial_card"],
            [ "PayerFinancialAccount", "trade.settlement.payment_means.payer_account" ],
            [ "PayeeFinancialAccount", "trade.settlement.payment_means.payee_account" ],
            [ "PayeeFinancialInstitution", "trade.settlement.payment_means.payee_institution" ],

            # -- EN16931: seller tax representative (BG-11) --------------
            [ "TaxRegistration", "trade.agreement.seller_tax_representative_party.tax_registrations" ],

            # -- EXTENDED: end user / settlement party detail ------------
            [ "TaxRegistration", "trade.agreement.end_user.tax_registrations" ],
            [ "TaxRegistration", "trade.settlement.invoicer.tax_registrations" ],
            [ "TaxRegistration", "trade.settlement.invoicee.tax_registrations" ],

            # -- COMFORT/EXTENDED: delivery party detail ------------------
            [ "TaxRegistration", "trade.delivery.ship_to.tax_registrations" ],
            [ "TaxRegistration", "trade.delivery.ship_from.tax_registrations" ],
            [ "TaxRegistration", "trade.delivery.ultimate_ship_to.tax_registrations" ],

            # -- BASIC/COMFORT: document references -----------------------
            [ "AdditionalReferencedDocument", "trade.agreement.additional_references" ],

            # -- BASIC/COMFORT/EXTENDED: allowances, charges & advance payments --
            [ "TradeAllowanceCharge", "trade.settlement.allowance_charge" ],
            [ "CategoryTradeTax", "trade.settlement.allowance_charge.trade_tax" ],
            [ "LogisticsServiceCharge", "trade.settlement.service_charge" ],
            [ "AppliedTradeTax", "trade.settlement.service_charge.trade_tax" ],
            [ "AdvancePayment", "trade.settlement.advance_payment" ],
            [ "IncludedTradeTax", "trade.settlement.advance_payment.included_trade_tax" ],

            # -- line level (trade.items) ----------------------------------
            [ "IncludedNote", "trade.items.document.notes" ],
            [ "LineAdditionalReferencedDocument", "trade.items.agreement.additional_references" ],
            [ "AllowanceCharge", "trade.items.agreement.gross.charge" ],
            [ "TradeAllowanceCharge", "trade.items.settlement.allowance_charge" ],
            [ "InvoiceReferencedDocument", "trade.items.settlement.invoice_referenced_document" ],
            [ "ProductCharacteristic", "trade.items.product.characteristics" ],
            [ "ProductClassification", "trade.items.product.classifications" ],
            [ "ProductInstance", "trade.items.product.instance" ],
            [ "ReferencedProduct", "trade.items.product.included_products" ],
            [ "TaxRegistration", "trade.items.delivery.ship_to.tax_registrations" ],
            [ "TaxRegistration", "trade.items.delivery.ultimate_ship_to.tax_registrations" ],
        ],
        key=lambda t: len(t[1].split(".")),
        reverse=True
    )


    def __init__(self, configfile, configparms):
        # use default config path if no configpath was given
        self.configfile = configfile if configfile else "config.json"
        # cmdline json parameters to override config & invoice
        self.params = configparms
        # load config
        self.load_config(self.configfile)
        # KoSIT validator
        self.validator = InvoiceValidator()

    def generate(self, invoice_file, out_file, save_xml, save_json, no_cleanup):
        """
        generate complete e-invoice
        1. generate plain PDF from invoice.json and template
        2. generate XML from invoice.json
        3. attach XML to generated PDF
        :param invoice_file: invoice JSON file
        :param out_file: filename of final PDF file
        :param save_xml: save XML file seperatly
        :param save_xml: save generated JSON file seperatly
        :param no_cleanup: don't cleanup after PDF generator if True
        :param params: json encoded params to override invoice json
        """
        # parse from json to python dict
        invoice = self.load_invoice(invoice_file, save_json)

        # generate invoice (PDF + XML)
        generator = InvoiceGenerator()
        xml = generator.generate(invoice, out_file, save_xml, no_cleanup)
        self.validate_xml(xml)

    def generate_pdf(self, invoice_file, out_file, no_cleanup):
        """generate PDF from invoice + template"""
        # parse from json to python dict
        invoice = self.load_invoice(invoice_file)

        # generate invoice PDF
        generator = InvoiceGenerator()
        pdf_bytes = generator.generate_pdf(invoice, no_cleanup)


    def generate_xml(self, invoice_file, out_file):
        # parse from json to python dict
        invoice = self.load_invoice(invoice_file)

        # generate invoice XML
        generator = InvoiceGenerator()
        xml_content = generator.generate_xml(invoice)
        # write outfile
        with open(out_file, "wb") as fd:
            fd.write(xml_content)
        self.validate_xml(xml_content)

    def attach_xml_to_pdf(self, xml, pdf_in_name, pdf_out_name):
        """attach invoice XML to invoice PDF"""
        generator = InvoiceGenerator()
        generator.attach_xml_to_pdf(xml, pdf_in_name, pdf_out_name)

    def validate_xml(self, xml):
        """validate XML invoice"""
        log.debug("validating invoice...")
        result = self.validator.validate(xml)
        if result:
            self.validator.print_failures(result)
        return result

    def load_config(self, configpath):
        """load globals from json file or use defaults"""
        try:
            log.info(f"loading config: \"{configpath}\"")
            with open(configpath, "r") as fd:
                self.config = json.load(fd)

        except FileNotFoundError as e:
            # use default config
            self.config = CONFIG_DEFAULT
            # write default config
            self.save_config(Invoicer.default_config_path(), CONFIG_DEFAULT)
            log.warning(f"failed to read config file: {e} (using default values)")

    def save_config(self, config_file, config):
        """dump config to file"""
        with open(config_file, "w") as fd:
            json.dump(config, fd, indent=4)

    def load_invoice(self, invoice_file, save_json):
        """load invoice data from json fd"""
        with open(invoice_file, "r") as fd:
            invoice = json.load(fd)
        # let invoice settings override config settings
        invoice = mergedict(invoice, self.config)
        # apply any invoice parameters that should be overridden
        invoice = mergedict(invoice, params_to_dict(self.params))

        # save json?
        if save_json:
            json_name = os.path.splitext(invoice_file,)[0] + "-generated.json"
            with open(json_name, "w") as fd:
                json.dump(invoice, fd, indent=4, default=str)
                log.info(f"saved \"{json_name}\"")

        # set precision for decimal.Decimal instances
        decimal.getcontext().prec = invoice['settings']['precision']

        # parse json input
        invoice['data'] = self._parse_json(invoice['data'])
        return invoice

    def _parse_json(self, data):
        """translate plain json into python dict"""
        # convert encoded tuples to python tuples
        self._tupelize(data)
        # convert string dates to python datetime objects
        self._datetimeize(data, self.config['settings']['date_format'])
        # convert numerals to Decimal()
        data = self._decimalize(data)

        # create drafthorse specific classes from json
        for (classname, path) in self.DRAFTHORSE_CLASSES:
            pathlist = path.split(".")
            apply_fun_at_path(
                data, pathlist,
                lambda values, classname=classname, pathlist=pathlist: [
                    self._json_to_obj(classname, o, pathlist) for o in values
                ]
            )
        return data

    def _json_to_obj(self, classname, data, path):
        """create a drafthorse specific object from json data"""
        log.debug(f"{path}: {classname}")
        klass = globals()[classname]
        obj = klass()
        dict_to_obj(data, obj, path)
        return obj

    @staticmethod
    def default_config_path():
        """return default config path"""
        return "./config.json"

    @staticmethod
    def _find_parents(dictionary, path):
        """return parent element from dictionary by path"""
        keys = path
        if not isinstance(keys, list):
            keys = keys.split(".")
        el = dictionary
        parents = []
        parent_el = None
        for key in keys:
            parent_el = el
            # didn't reach our element, yet
            if isinstance(el[key], dict):
                el = el[key]
            # handle list elements (return parent of every list item)
            elif isinstance(el[key], list):
                for item in el[key]:
                    # list with remaining past keys
                    listkeys = keys[keys.index(key)+1:]
                    # collect parent
                    parents += Invoicer._find_parents(item, listkeys)
                # don't iterate path any further
                return parents

        parents += [ parent_el ]
        return parents


    @staticmethod
    def _tupelize(d):
        """convert json encoded tuples to python tuples"""
        for key, value in d.items():
            # got no dict?
            if not isinstance(value, (dict,list)):
                # skip
                continue
            # handle list of dicts?
            if isinstance(value, list):
                for item in value:
                    if not isinstance(item, dict):
                        continue
                    Invoicer._tupelize(item)
                continue
            # it's a dict but is it a "tuple dict"?
            if "is_tuple" in value:
                # create tuple from values list
                d[key] = tuple(value['values'])
                log.debug(f"{key} = {d[key]}")
                continue
            # check other nested dicts
            # @todo recursiveness
            Invoicer._tupelize(value)

    @staticmethod
    def _decimalize(d):
        """convert floatish types to Decimal()"""
        # try to convert any floatish value to Decimal()
        if isinstance(d, (float, int)):
            # convert to decimal
            return Decimal(str(d))
        # got a list?
        elif isinstance(d, list):
            r = []
            for item in d:
                r += [ Invoicer._decimalize(item) ]
            return r
        # got a tuple?
        elif isinstance(d, tuple):
            r = []
            for item in d:
                r += [ Invoicer._decimalize(item) ]
            return tuple(r)
        # got a nested dict?
        elif isinstance(d, dict):
            r = {}
            for key, value in d.items():
                # some recursive fun
                # @todo improve this - until then better NOT pass untrusted input
                r[key] = Invoicer._decimalize(value)
            return r
        return d

    @staticmethod
    def _datetimeize(d, date_format):
        """convert string values in known paths to python datetime objects"""
        # parse date strings or set current timestamp for fields without value
        for path in Invoicer.DATE_PATHS:
            pathlist = path.split(".")
            # last element is key of datetime
            datekey = pathlist[-1]
            try:
                elements = Invoicer._find_parents(d, pathlist)
            except KeyError:
                # path doesn't exist
                continue
            # iterate all parents
            for el in elements:
                # if value is null, we use the current time
                if el[datekey] is None:
                    el[datekey] = datetime.now(timezone.utc)
                # if value is string, try to parse it
                elif isinstance(el[datekey], str):
                    el[datekey] = datetime.strptime(
                        el[datekey], date_format
                    )
                    log.debug(f"{path} -> {el[datekey]}")


# ---------------------------------------------------------------------
log = logging.getLogger(__name__)
