"""generate PDF from input various content"""

import logging
import os
import subprocess


class Generator:
    """base class for all generators"""
    def process_page(self, page, content, out_file):
        """just save jinja output"""
        with open(out_file, "wb") as fd:
            fd.write(content)
        return out_file

    def generate(self, contentfiles, outfilename):
        raise NotImplementedError


class GeneratorPlain(Generator):
    """simply write jinja output to files"""

    def generate(self, contentfiles, outfilename):
        # do nothing by default
        pass


class GeneratorRsvg(Generator):
    """generate PDF from SVG using rsvg-convert"""

    def __init__(self):
        # check rsvg-convert available
        self.contenfiles = []
        return

    def generate(self, contentfiles, outfilename):
        """generate PDF file from content"""
        if not isinstance(contentfiles, list):
            contentfiles = [ contentfiles ]
        self.contentfiles = contentfiles
        run_command(
            [ "rsvg-convert", "-f", "pdf", "-o", outfilename ] +  contentfiles
        )

    def cleanup(self):
        if self.contentfiles:
            log.debug(f"deleting \"{self.contentfiles}\"")
            for file in self.contentfiles:
                os.remove(file)


# ---------------------------------------------------------------------
def run_command(command: list[str]) -> None:
    """safely run a system command and return its output"""
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, check=True
        )
        log.debug(f"{command}: {result.stdout}")
        return True

    except subprocess.CalledProcessError as e:
        log.error(f"error executing: \"{' '.join(command)}\":\n{e.stderr}")
        return False


log = logging.getLogger(__name__)
