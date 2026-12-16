$ErrorActionPreference = 'Stop'
python -m uvicorn app.main:create_app --factory --reload
