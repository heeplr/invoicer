
import sys

from drafthorse.models.document import Document
from jinja2 import Environment, ChoiceLoader, FileSystemLoader, PackageLoader, select_autoescape
import logging

from invoicer.cefact import CEFACT
from invoicer.financial_institutes import Banks
from invoicer.generators import *
from invoicer.util import *


class InvoiceGenerator:

    def __init__(self):
        # bank attribute helper
        self.banks = Banks()
        # unit -> symbol lookup helper
        self.cefact = CEFACT()
        # jinja environment
        self.env = Environment(
            loader=ChoiceLoader([
                FileSystemLoader(os.getcwd()),
                PackageLoader(__package__, 'templates'),
            ]),
            autoescape=select_autoescape(['html', 'xml', 'svg'])
        )

    def generate(self, invoice, out_file, save_xml, no_cleanup):
        """
        generate complete e-invoice
        1. generate plain PDF from invoice.json and template
        2. generate XML from invoice.json
        3. attach XML to generated PDF
        :param invoice_file: invoice JSON file
        :param out_file: filename of final PDF file
        :param save_xml: save XML file seperatly
        :param save_json: save generated JSON separatly
        :param no_cleanup: don't cleanup after PDF generator if True
        :param params: json encoded params to override invoice json
        """
        # generate XML
        xml_content = self.generate_xml(invoice)

        # generate PDF from invoice + template
        out_file = self.generate_pdf(invoice, out_file, no_cleanup)

        # did we use a PDF generator?
        if out_file.lower().endswith(".pdf"):
            # attach XML to PDF
            self.attach_xml_to_pdf(xml_content, out_file, out_file)

        # keep XML?
        if save_xml:
            xml_name = os.path.splitext(out_file,)[0] + ".xml"
            with open(xml_name, "wb") as fd:
                fd.write(xml_content)
            log.info(f"saved \"{xml_name}\"")

        return xml_content

    def generate_pdf(self, invoice, out_file, no_cleanup=False):
        """generate PDF from invoice and template"""

        pagecount = self._pagecount(invoice)
        itemcount = len(invoice['data']['trade']['items'])
        log.info(f"generating {pagecount} pages for {itemcount} items")

        # default PDF generator
        generator = None
        # initialize generator
        match invoice['settings']['generator']:
            # generate plain HTML
            case "plain":
                generator = GeneratorPlain()
                # replace default .pdf suffix
                out_file = ".".join(out_file.split(".")[0:-1] + ["txt"])

            # generate SVG
            case "rsvgconvert":
                generator = GeneratorRsvg()

            case _:
                raise ValueError(f"unknown output generator requested: {invoice['generator']}")

        # load all templates
        templates = invoice['settings']['template_for_page']
        for page, templatename in templates.items():
            templates[page] = self.env.get_template(templates[page])

        # loopup payee's financial institution name to provide for
        # the template generator since zugferd doesn't support a
        # printable name
        payee_institution_name = self.banks.by_bic(
            str(invoice['data']['trade']['settlement']['payment_means'][0].payee_institution.bic)
        )['shortname']

        # create pages
        pages = []
        # keep track of items
        allitems = list(invoice['data']['trade']['items'])
        items_processed = 0

        # generate all pages
        for page in range(1, pagecount+1):
            log.debug(f"generating page {page}...")

            # get default template
            template = templates['*']
            # get template for this page if one is defined
            if str(page) in templates:
                template = templates[str(page)]
            log.debug(f"using template: {template}")

            # calculate amount of items on this page
            rowcount = self._page_rowcount(invoice, page)
            # last page?
            if page == pagecount:
                rowcount = self._page_rowcount_w_footer(invoice, page)

            # pass paginated items
            items = allitems[items_processed:items_processed + rowcount]
            invoice['data']['trade']['items'] = items
            # fill in template (pass invoice, config and parameters)
            print_content =  template.render(
                **invoice['data'],
                **invoice['settings'],
                page=page,
                pagecount=pagecount,
                symbol=self.cefact.symbol,
                payee_institution_name=payee_institution_name
            ).encode("utf-8")

            # add processed items
            items_processed += rowcount

            # generate filename in case generator needs it
            fsplit = os.path.splitext(out_file,)
            # use suffix from template
            suffix = os.path.splitext(template.name,)[-1]
            filename = fsplit[0] + f"_{page}" + suffix
            # process print_content to generate pages in out_files
            pages += [ generator.process_page(page, print_content, filename) ]


        # generate pdf
        generator.generate(pages, out_file)
        # cleanup generator stuff
        if no_cleanup:
            return

        if hasattr(generator, "cleanup"):
            generator.cleanup()

        return out_file

    def generate_xml(self, invoice):
        """"generate digital invoice XML"""
        # monkeypatch namespace
        # ~ drafthorse.models.NS_RSM = "urn:ce.eu:en16931:2017:xoev-de:kosit:standard:xrechnung-1"
        # new drafthorse document
        self.doc = Document()
        # copy 'data' nodes to drafthorse Document()
        # (invoice overrides config if data is contained in both)
        dict_to_obj(invoice['data'], self.doc)
        log.info(
            f"generating invoice {self.doc.header.id} - "
            f"Issue date: {self.doc.header.issue_date_time}\""
        )
        xml_content = self.doc.serialize(schema=invoice['settings']['schema'])
        return xml_content

    def attach_xml_to_pdf(self, xml, pdf_in_name, pdf_out_name):
        from drafthorse.pdf import attach_xml
        # Attach XML to an existing PDF.
        # Note that the existing PDF should be compliant to PDF/A-3!
        # You can validate this here: https://www.pdf-online.com/osa/validate.aspx
        with open(pdf_in_name, "rb") as fd:
            new_pdf_bytes = attach_xml(fd.read(), xml)

        with open(pdf_out_name, "wb") as fd:
            fd.write(new_pdf_bytes)

    def _page_rowcount(self, invoice, page):
        """get max. amount of lines for certain page"""
        # infinite rows if there's no rowcount setting
        if "rowcount_per_page" not in invoice['settings']:
            return sys.maxsize

        rowcount = invoice['settings']['rowcount_per_page']['*']['wo_footer']
        if str(page) in invoice['settings']['rowcount_per_page']:
            rowcount = invoice['settings']['rowcount_per_page'][str(page)]['wo_footer']
        return rowcount

    def _page_rowcount_w_footer(self, invoice, page):
        """get max. amount of lines for certain page"""
        # infinite rows if there's no rowcount setting
        if "rowcount_per_page" not in invoice['settings']:
            return sys.maxsize

        rowcount = invoice['settings']['rowcount_per_page']['*']['w_footer']
        if str(page) in invoice['settings']['rowcount_per_page']:
            rowcount = invoice['settings']['rowcount_per_page'][str(page)]['w_footer']
        return rowcount

    def _pagecount(self, invoice):
        """calculate total amount of pages for this invoice"""
        # always treat as single page if there's no rowcount setting
        if "rowcount_per_page" not in invoice['settings']:
            return 1

        pagecount = 0
        itemcount = len(invoice['data']['trade']['items'])
        while itemcount > 0:
            # start with page 1
            pagecount += 1

            # max. rows for this page
            max_rows = invoice['settings']['rowcount_per_page']['*']['wo_footer']
            max_rows_w_footer = invoice['settings']['rowcount_per_page']['*']['w_footer']
            if str(pagecount) in invoice['settings']['rowcount_per_page']:
                max_rows = invoice['settings']['rowcount_per_page'][str(pagecount)]['wo_footer']
                max_rows_w_footer = invoice['settings']['rowcount_per_page'][str(pagecount)]['w_footer']

            # fits on page with footer?
            if itemcount <= max_rows_w_footer:
                # this is the last page
                break
            # fits on same page without footer?
            elif itemcount <= max_rows:
                # need one more page for footer
                pagecount += 1
                break

            itemcount -= max_rows
            continue

        return pagecount


# ---------------------------------------------------------------------
log = logging.getLogger(__name__)
