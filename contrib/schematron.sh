#!/usr/bin/env sh

# download KoSIT schematron

function error() {
    echo "error: $1" >&2
    exit 1
}

URL="https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/latest/download/validator-configuration-xrechnung"
SCRIPT_DIR=$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )
DST_PATH="${SCRIPT_DIR}/../invoicer/schematron"

# find latest release
latest="$(curl -s https://api.github.com/repos/itplr-kosit/validator-configuration-xrechnung/releases/latest | sed 's/[()\",{}]/ /g; s/ /\n/g' | grep '\.zip' | tail -n1)"

# download zip
echo "downloading: ${latest}"
curl -s -L "${latest}" > "schematron.zip" || error curl
zipfile="$(realpath schematron.zip)" || error realpath
# extract zip
cd "${DST_PATH}" || error cd
unzip "${zipfile}" || error unzip
cd - || error cd

# delete
rm "schematron.zip"
