"""cli application"""

import click
import enum
import logging
import os
from invoicer import Invoicer

# @pass_invoicer decorator
pass_invoicer = click.make_pass_decorator(Invoicer)

class Loglevel(enum.Enum):
    DEBUG = logging.DEBUG
    INFO = logging.INFO
    WARNING = logging.WARNING
    ERROR = logging.ERROR
    CRITICAL = logging.CRITICAL


# -----------------------------------------------------------------------------
@click.group()
@click.option('--loglevel', '-l', type=click.Choice(Loglevel, case_sensitive=False), default="info", help="set loglevel", show_choices=True)
@click.option('--logfile', '-L', type=click.Path("w"), help="path to where log output should be written")
@click.option('--config', '-c', type=click.Path("r"), help='path to config file')
@click.option('--parameter', '-p', "parameters", type=str, default=[], help='json to override a config parameter', multiple=True)
@click.pass_context
def invoicer(ctx, loglevel, config, logfile, parameters):
    """create invoices from templates and JSON data"""
    # logging settings
    logformat = "%(message)s"
    if(loglevel.value == logging.DEBUG):
        logformat = "%(asctime)s %(levelname)s %(funcName)s(): %(message)s"
    logging.basicConfig(filename=logfile, level=loglevel.value, format=logformat)
    # create new instance and store in context
    ctx.obj = Invoicer(configfile=config, configparms=parameters)


@invoicer.command(short_help="attach XML to pdf")
@click.option('--overwrite', '-o', type=bool, is_flag=True, default=False, help="overwrite PDF input file")
@click.argument('xml', type=click.Path(exists=True))
@click.argument('pdf', type=click.Path(exists=True))
@pass_invoicer
def attach_xml(invoicer, xml, pdf, overwrite):
    """attach previously generated XML to existing PDF"""
    # overwrite PDF?
    if overwrite:
        pdfoutname = pdf
    else:
        # create filename for new file
        n = os.path.splitext(pdf,)
        pdfoutname = n[0] + "_xml" + n[1]

    with open(xml, "rb") as fd:
        invoicer.attach_xml_to_pdf(fd.read(), pdf, pdfoutname)


@invoicer.command(short_help="validate XRechnung XML")
@click.argument('xml', type=click.Path(exists=True))
@pass_invoicer
def validate_xml(invoicer, xml):
    with open(xml, "rb") as fd:
        result = invoicer.validate_xml(fd.read())
    # errors were already printed, exit abnormally
    if len(result) > 0:
        exit(1)
    # print success message
    invoicer.validator.print_result(result)

@invoicer.command(short_help="create invoice PDF, XML and attach XML to generated PDF")
@click.option('--save-xml', '-x', type=bool, is_flag=True, default=False, help='keep generated XML file')
@click.option('--save-json', '-j', type=bool, is_flag=True, default=False, help="keep generated final json")
@click.option('--no-cleanup', '-n', type=bool, is_flag=True, default=False, help="don't cleanup after PDF generator")
@click.argument('invoice-json', type=click.Path(exists=True))
@click.argument('pdf-out', type=click.Path(), required=False)
@pass_invoicer
def generate(invoicer, invoice_json, pdf_out, save_xml, save_json, no_cleanup):
    """generate XML output from JSON input"""
    # outfilename given?
    if not pdf_out:
        # generate filename
        n = os.path.splitext(invoice_json,)
        pdf_out = n[0] + ".pdf"

    invoicer.generate(
        invoice_file=invoice_json,
        out_file=pdf_out,
        save_xml=save_xml,
        save_json=save_json,
        no_cleanup=no_cleanup
    )

@invoicer.command(short_help="create PDF from template")
@click.option('--no-cleanup', '-n', type=bool, is_flag=True, default=False, help="don't cleanup after PDF generator")
@click.argument('invoice-json', type=click.Path(exists=True))
@click.argument('pdf-out', type=click.Path(), required=False)
@pass_invoicer
def generate_pdf(invoicer, invoice_json, pdf_out, no_cleanup):
    """generate PDF from invoice + template"""
    # outfilename given?
    if not pdf_out:
        # generate filename
        n = os.path.splitext(invoice_json,)
        pdf_out = n[0] + ".pdf"
    invoicer.generate_pdf(
        invoice_file=invoice_json,
        out_file=pdf_out,
        no_cleanup=no_cleanup
    )

@invoicer.command(short_help="create XML")
@click.argument('invoice-json', type=click.Path(exists=True))
@click.argument('xml-out', type=click.Path(), required=False)
@pass_invoicer
def generate_xml(invoicer, invoice_json, xml_out):
    """generate XML from invoice"""
    # outfilename given?
    if not xml_out:
        # generate filename
        n = os.path.splitext(invoice_json,)
        xml_out = n[0] + ".xml"
    invoicer.generate_xml(invoice_json, xml_out)


# ------------------------------------------------------------------------------
def main():
    """wrapper for click"""
    # enable -h for help
    names = ['-h', '--help']
    invoicer(help_option_names=names, obj={})

if __name__ == "__main__":
    """if someone really starts us directly"""
    main()
