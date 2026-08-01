""""validate XRechnung"""

import logging
from lxml import etree
from saxonche import PySaxonProcessor
import os

SVRL_NS = "http://purl.oclc.org/dsdl/svrl"
NSMAP = {"svrl": SVRL_NS}
SCHEMATA = ["EN16931-CII-validation.xslt", "EN16931-UBL-validation.xslt"]


class InvoiceValidator:
    """
    Validate a UBL XRechnung XML file using the official KoSIT
    Schematron .xslt with Saxon/C (via the Python package saxonche).
    """

    def validate(self, xml):
        """return list of validation failures"""
        # result of tests
        failed = []
        # validate CII and UBL
        for schematron_xslt in SCHEMATA:
            xslt_path = os.path.join(os.path.dirname(__file__), "schematron", schematron_xslt)
            svrl_root = self._run_schematron_with_saxon(xml, xslt_path)
            failed += self._extract_failed_asserts(svrl_root)

        return failed

    def print_result(self, failed):
        """output validation results"""
        log.info(f"\nValidation results:")
        log.info("=" * 70)
        if not failed:
            log.info("✅ No Schematron business rule violations found.")
            return

        self.print_failures(failed)

    def print_failures(self, failed):
        """output only failed rule asserts"""
        log.info(f"❌ {len(failed)} rule(s) failed:")
        for i, f in enumerate(failed, 1):
            log.info(f"\n[{i}] Rule: {f['rule_id']}")
            if f["location"]:
                log.info(f"\tLocation: {f['location']}")
            log.info(f"\tMessage: {f['message']}")

    def _run_schematron_with_saxon(self, xml, xslt_path):
        """run a compiled Schematron XSLT (XSLT 2.0) using Saxon/C."""
        log.debug(f"using \"{xslt_path}\"")
        with PySaxonProcessor(license=False) as proc:
            proc.set_configuration_property("http://saxon.sf.net/feature/allowedProtocols", "")
            xslt_proc = proc.new_xslt30_processor()
            doc = proc.parse_xml(xml_text=xml.decode("utf-8"))
            # read stylesheet
            stylesheet = open(xslt_path).read()
            # compile stylesheet
            executable = xslt_proc.compile_stylesheet(stylesheet_text=stylesheet)
            # Perform the transformation (Schematron → SVRL)
            result = executable.transform_to_string(xdm_node=doc)

        # Parse the SVRL result as XML
        svrl_root = etree.fromstring(result.encode("utf-8"))
        return svrl_root

    def _extract_failed_asserts(self, svrl_root):
        """extract failed-assert elements from the SVRL report."""
        failed = []
        for fa in svrl_root.findall(".//svrl:failed-assert", namespaces=NSMAP):
            test = fa.get("test") or ""
            rule_id = fa.get("id") or fa.get("flag") or ""
            location = fa.get("location") or ""
            text_el = fa.find("svrl:text", namespaces=NSMAP)
            message = text_el.text.strip() if text_el is not None and text_el.text else ""
            failed.append({"test": test, "rule_id": rule_id, "location": location, "message": message})
        return failed


# ---------------------------------------------------------------------
log = logging.getLogger(__name__)
