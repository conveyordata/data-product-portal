#!/usr/bin/env bash
[[ -d ${VIRTUAL_ENV:-} ]] || unset VIRTUAL_ENV

# Extract all router files and check their coverage
cd ./../backend || exit

# Plain python3 where Poetry isn't installed, as in CI's coverage job: stdlib only.
PYTHON=(python3)
command -v poetry >/dev/null && PYTHON=(poetry run python)

if "${PYTHON[@]}" -c "
import xml.etree.ElementTree as ET

tree = ET.parse('coverage.xml')
root = tree.getroot()
files = [f for f in root.findall(\".//class\") if 'router' in f.get('name', '')]
failed = [f.get('filename') for f in files if float(f.get('line-rate', 0)) < 1.0]
if failed:
    print(f'❌ The following router files do not have 100% coverage: {failed}')
    exit(1)
else:
    print('✅ All router files have 100% coverage!')
"; then
    echo "Coverage check passed!"
else
    echo "Coverage check failed!"
    exit 1
fi
