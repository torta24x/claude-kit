#!/bin/bash
# Turn on the pre-push scan for this clone.
cd "$(dirname "$0")/.." || exit 1
chmod +x tools/public-scan tools/render-placeholders tools/hooks/pre-push
git config core.hooksPath tools/hooks
echo "pre-push scan on (core.hooksPath=tools/hooks)"
