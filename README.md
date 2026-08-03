
# invoicer

* generates invoice from JSON data
* use jinja2 to fill in template
* generate PDF
* generate ZUGFeRD XML using [drafthorse](https://github.com/pretix/python-drafthorse/)
* validate ZuGFeRD XML
* attach XML to PDF


# Introduction

There are two json files:

1. **config.json**
...with global settings that won't change.


2. **invoice.json**
...with settings specific to each invoice.


Both files contain a `data` and a `settings` node.

* `data` contains the actual ZUGFeRD data
* `settings` contains our own configuration options

All settings can be in both `config.json` and `invoice.json`.
Colliding settings in `invoice.json` will override settings in `config.json`.


# Usage

```bash
$ invoicer --help
Usage: invoicer [OPTIONS] COMMAND [ARGS]...

  create invoices from templates and JSON data

Options:
  -l, --loglevel [debug|info|warning|error|critical]
                                  set loglevel
  -L, --logfile PATH              path to where log output should be written
  -c, --config PATH               path to config file
  -p, --parameter TEXT            json to override a config parameter
  -h, --help                      Show this message and exit.

Commands:
  attach-xml    attach XML to pdf
  generate      create invoice PDF, XML and attach XML to generated PDF
  generate-pdf  create PDF from template
  generate-xml  create XML
  validate-xml  validate XRechnung XML
```

```bash
$ invoicer generate --help
loading config: "config.json"
Usage: invoicer generate [OPTIONS] INVOICE_JSON [PDF_OUT]

  generate XML output from JSON input

Options:
  -x, --save-xml    keep generated XML file
  -j, --save-json   keep generated final json
  -n, --no-cleanup  don't cleanup after PDF generator
  -h, --help        Show this message and exit.
```


# Examples

```$ invoicer generate examples/invoice.json```

Use custom config and set output filename:

```$ invoicer --config examples/config.json generate examples/invoice.json output.pdf```

Set a parameter from commandline argument:

```$ invoicer --parameter '{ "data":{ "trade":{ "settlement":{ "terms": [{ "due": "01.01.2050" }]}}}}' generate examples/invoice.json```


# TODO
* add WeasyPrint generator?
