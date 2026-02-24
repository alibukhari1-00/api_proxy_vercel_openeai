from fastapi import Request
from fastapi.responses import JSONResponse
import os
from openai import OpenAI
from supabase import create_client
import time

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

client = OpenAI(api_key=OPENAI_API_KEY)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

MODEL_PRICING = {
    "gpt-4o-mini": {"input": 0.00000015, "output": 0.0000006},
    "gpt-4o": {"input": 0.000005, "output": 0.000015}
}

async def handler(request: Request):
    body = await request.json()

    auth = request.headers.get("authorization")
    if not auth or not auth.startswith("Bearer "):
        return JSONResponse(status_code=401, content={"error": "Missing Bearer token"})

    user_key = auth.split(" ")[1]

    user_query = supabase.table("users").select("*").eq("api_key", user_key).execute()
    if not user_query.data:
        return JSONResponse(status_code=401, content={"error": "Invalid API key"})

    user = user_query.data[0]

    if not user["active"]:
        return JSONResponse(status_code=403, content={"error": "User disabled"})

    model = body.get("model")

    if model not in user["allowed_models"]:
        return JSONResponse(status_code=403, content={"error": "Model not allowed"})

    if user["tokens_used"] >= user["monthly_limit"]:
        return JSONResponse(status_code=403, content={"error": "Monthly limit exceeded"})

    try:
        response = client.chat.completions.create(
            model=model,
            messages=body.get("messages"),
            max_tokens=body.get("max_tokens", 300)
        )
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

    usage = response.usage

    input_price = MODEL_PRICING[model]["input"]
    output_price = MODEL_PRICING[model]["output"]

    cost = (
        usage.prompt_tokens * input_price +
        usage.completion_tokens * output_price
    )

    # Update user tokens
    new_total = user["tokens_used"] + usage.total_tokens

    supabase.table("users_final").update({
        "tokens_used": new_total
    }).eq("api_key", user_key).execute()

    # Log usage
    supabase.table("usage_logs_final").insert({
        "username": user["username"],
        "model": model,
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "cost": cost
    }).execute()

    return response.model_dump()