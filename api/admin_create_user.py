from fastapi import Request
from fastapi.responses import JSONResponse
import os
import secrets
from supabase import create_client

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_SECRET = os.environ.get("ADMIN_SECRET")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

async def handler(request: Request):
    admin_key = request.headers.get("admin-key")

    if admin_key != ADMIN_SECRET:
        return JSONResponse(status_code=403, content={"error": "Admin access required"})

    body = await request.json()

    username = body.get("username")
    role = body.get("role")
    allowed_models = body.get("allowed_models")
    monthly_limit = body.get("monthly_limit", 100000)

    api_key = "sk_" + secrets.token_hex(16)

    supabase.table("users").insert({
        "username": username,
        "api_key": api_key,
        "role": role,
        "allowed_models": allowed_models,
        "monthly_limit": monthly_limit
    }).execute()

    return {
        "username": username,
        "api_key": api_key,
        "role": role,
        "allowed_models": allowed_models
    }