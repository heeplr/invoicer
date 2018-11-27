
# invoicer

Thin layer for [drafthorse](https://github.com/pretix/python-drafthorse/)
to create digital invoices from json input.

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

```
Usage: invoicer [OPTIONS] COMMAND [ARGS]...

  create invoices from templates and JSON data

Options:
  -l, --loglevel [debug|info|warning|error|critical]
                                  set loglevel
  -L, --logfile PATH              path to where log output should be written
  -c, --configfile PATH           path to config file
  -p, --parameter TEXT            json to override a config parameter
  -h, --help                      Show this message and exit.

Commands:
  browse    list various parameter constants
  generate  create invoice
```

Example:

```$ invoicer generate invoice.json```
