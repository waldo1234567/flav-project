#!/bin/bash
exec uvicorn lambdas.mcp_server:app --host 0.0.0.0 --port $PORT