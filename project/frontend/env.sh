#!/bin/sh
# Injects the API_GATEWAY_URL environment variable into a config.js file
# that index.html loads BEFORE its own script. This lets the same built
# frontend image be pointed at any API Gateway VM without rebuilding.

echo "window.API_BASE_URL = \"${API_GATEWAY_URL}\";" > /usr/share/nginx/html/config.js
