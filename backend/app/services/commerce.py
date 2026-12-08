"""Server-authoritative plans, promos, usage and BYOK credential metadata.

The API never accepts a plan, role or quota from the client. Cloud deployments
use the commerce migration's PostgreSQL tables; authenticated local development
uses a per-user JSON file for local development.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import uuid
from threading import Lock
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.tenant import cloud, current_scope, data_directory, scope
from app.services.cloud_db import connect

FEATURES = ("youtube", "instagram", "pdf", "documents", "audio", "web", "search", "chat")
PLANS: dict[str, dict[str, Any]] = {
    "free": {"name": "Free", "price_paise": 0, "limits": dict(zip(FEATURES, (3, 5, 5, 10, 3, 10, 50, 25)))},
    "plus": {"name": "Plus", "price_paise": 29900, "limits": dict(zip(FEATURES, (20, 30, 30, 50, 20, 60, 500, 200)))},
    "pro": {"name": "Pro", "price_paise": 19900, "limits": dict(zip(FEATURES, (20, 30, 30, 50, 20, 60, 500, 200)))},
}
PLAN_RANK = {"free": 0, "plus": 1, "pro": 2}
_promo_lock = Lock()
_usage_lock = Lock()


class CommerceError(ValueError):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.status = code, status


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _period() -> str:
    return _now().strftime("%Y-%m")


def _local_path() -> Path:
    folder = data_directory()
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "commerce.json"


def _local_promos_path() -> Path:
    """Shared development-only promo store.

    Production always uses Supabase. Local Docker development needs one shared
    store so an administrator can create a campaign and a different signed-in
    user can redeem it without sharing either user's private data file.
    """
    folder = Path(get_settings().data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "admin-promos.json"


def _local_promos() -> dict:
    path = _local_promos_path()
    if not path.exists():
        return {"promos": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data.get("promos"), list) else {"promos": []}
    except (OSError, json.JSONDecodeError):
        return {"promos": []}


def _save_local_promos(data: dict) -> None:
    path = _local_promos_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def _local() -> dict:
    path = _local_path()
    default = {"subscription": {"base_plan": "free", "status": "active"}, "usage": {}, "credentials": {}, "preferences": {}, "grants": [], "roles": ["member"]}
    if not path.exists():
        return default
    try:
        return {**default, **json.loads(path.read_text(encoding="utf-8"))}
    except (OSError, json.JSONDecodeError):
        return default


def _save_local(data: dict) -> None:
    path = _local_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(path)


def plan_catalog() -> list[dict]:
    return [{"key": key, "name": values["name"], "price_paise": values["price_paise"], "currency": "INR", "limits": values["limits"]} for key, values in PLANS.items() if key != "plus"]


def bootstrap_account() -> None:
    """Create the default server-owned account rows idempotently."""
    if not cloud():
        state = _local()
        # The configured UUID is the only local-development bootstrap route.
        # It must match a real authenticated Supabase user; email and promos
        # never confer an administrative role. Anonymous local users simply
        # have no scope, so resolve it defensively instead of 403ing them.
        owner_bootstrap = get_settings().owner_bootstrap_user_id
        current = current_scope.get()
        if owner_bootstrap and current is not None and owner_bootstrap == current.user_id:
            state["roles"] = sorted(set(state.get("roles", []) + ["owner"]))
        _save_local(state)
        return
    user = scope().user_id
    with connect() as conn:
        conn.execute("INSERT INTO public.mm_profiles(user_id) VALUES (%s) ON CONFLICT(user_id) DO NOTHING", (user,))
        conn.execute("INSERT INTO public.mm_subscriptions(user_id) VALUES (%s) ON CONFLICT(user_id) DO NOTHING", (user,))
        conn.execute("INSERT INTO public.mm_user_roles(user_id,role) VALUES (%s,'member') ON CONFLICT(user_id,role) DO NOTHING", (user,))
        # Owner access comes only from a deployment secret bound to an already
        # authenticated Supabase UUID. No email/password or promo can grant it.
        if get_settings().owner_bootstrap_user_id == user:
            conn.execute("INSERT INTO public.mm_user_roles(user_id,role,granted_by) VALUES (%s,'owner',%s) ON CONFLICT(user_id,role) DO UPDATE SET revoked_at=NULL", (user, user))
        conn.commit()


def _cloud_state() -> tuple[str, list[str], list[dict]]:
    bootstrap_account()
    user = scope().user_id
    with connect() as conn:
        subscription = conn.execute("SELECT base_plan FROM public.mm_subscriptions WHERE user_id=%s", (user,)).fetchone()
        roles = [row[0] for row in conn.execute("SELECT role FROM public.mm_user_roles WHERE user_id=%s AND revoked_at IS NULL", (user,)).fetchall()]
        grants = conn.execute("""SELECT id::text,plan_key,cohort,expires_at FROM public.mm_access_grants
            WHERE user_id=%s AND revoked_at IS NULL AND starts_at <= now() AND expires_at > now()""", (user,)).fetchall()
    return (subscription[0] if subscription else "free", roles or ["member"], [{"id": x[0], "plan": x[1], "cohort": x[2], "expires_at": x[3].isoformat()} for x in grants])


def entitlement() -> dict:
    bootstrap_account()
    if cloud():
        base, roles, grants = _cloud_state()
    else:
        state = _local()
        base = state["subscription"].get("base_plan", "free")
        roles = state.get("roles", ["member"])
        grants = [g for g in state.get("grants", []) if g.get("expires_at", "") > _now().isoformat() and not g.get("revoked")]
    effective = base if base in PLANS else "free"
    for grant in grants:
        candidate = grant.get("plan", "free")
        if PLAN_RANK.get(candidate, -1) > PLAN_RANK[effective]:
            effective = candidate
    role = "owner" if "owner" in roles else "admin" if "admin" in roles else "member"
    usage = get_usage(effective)
    return {"role": role, "base_plan": base, "effective_plan": effective, "beta_tester": any(g.get("cohort") == "beta_tester" for g in grants), "grants": grants, "usage": usage, "period": _period(), "ai_mode": provider_mode()}


def get_usage(plan: str | None = None) -> dict[str, dict]:
    # Identity is only needed for per-user cloud counters. The anonymous
    # local workspace shares one JSON quota file, so resolving scope here
    # would 403 every metered endpoint for signed-out local users.
    period = _period()
    used: dict[str, int] = {}
    if cloud():
        user = scope().user_id
        bootstrap_account()
        with connect() as conn:
            rows = conn.execute("SELECT feature_key,consumed FROM public.mm_usage_counters WHERE user_id=%s AND period_key=%s", (user, period)).fetchall()
        used = {key: int(count) for key, count in rows}
    else:
        used = _local().get("usage", {}).get(period, {})
    selected = plan or entitlement()["effective_plan"]
    limits = PLANS[selected]["limits"]
    return {key: {"used": int(used.get(key, 0)), "limit": value, "remaining": max(0, value - int(used.get(key, 0)))} for key, value in limits.items()}


FEATURE_CAPABILITIES = {
    "youtube": ("llm", "embeddings", "transcription"),
    "instagram": ("llm", "embeddings", "transcription"),
    "pdf": ("llm", "embeddings"), "documents": ("llm", "embeddings"),
    "audio": ("llm", "embeddings", "transcription"),
    "web": ("llm", "embeddings"), "search": ("embeddings",),
    "chat": ("llm", "embeddings"), "compare": ("llm",), "graph_rebuild": ("llm",),
}


def capability_status() -> dict:
    result = {}
    for purpose in ("llm", "embeddings", "transcription"):
        try:
            route = provider_route(purpose)
            if purpose == "embeddings":
                settings = get_settings()
                if settings.embedding_provider != "gemini" or route["provider"] != "gemini" or route["model"] != settings.embedding_model:
                    raise CommerceError("EMBEDDING_MIGRATION_REQUIRED", "The configured embedding index is not compatible.", 409)
            result[purpose] = {"ready": True, "provider": route["provider"]}
        except CommerceError as exc:
            result[purpose] = {"ready": False, "code": exc.code, "message": str(exc)}
    return result


def require_feature_providers(feature: str) -> None:
    for purpose in FEATURE_CAPABILITIES.get(feature, ()):
        try:
            route = provider_route(purpose)
            if purpose == "embeddings":
                settings = get_settings()
                if settings.embedding_provider != "gemini" or route["provider"] != "gemini" or route["model"] != settings.embedding_model:
                    raise CommerceError("EMBEDDING_MIGRATION_REQUIRED", "The configured embedding index is not compatible.", 409)
        except CommerceError as exc:
            if exc.code == "EMBEDDING_MIGRATION_REQUIRED":
                raise
            raise CommerceError("BYOK_REQUIRED", f"Set up your {purpose} provider in AI Providers before using {feature}.", 409) from None


def reserve(feature: str, idempotency_key: str = "") -> dict:
    """Atomically charge one accepted feature action. Call before expensive work."""
    if feature not in FEATURES:
        raise CommerceError("UNKNOWN_FEATURE", "Unsupported metered feature")
    require_feature_providers(feature)
    # Queue workers execute an already-reserved request; retries must not charge again.
    owner = current_scope.get()
    if owner is not None and owner.job_id:
        return {"feature": feature, "already_reserved": True}
    ent = entitlement()
    limit = PLANS[ent["effective_plan"]]["limits"][feature]
    # Same as get_usage: the local quota file is shared, so identity is
    # only resolved for per-user cloud counters (middleware guarantees a
    # scope there; anonymous local users must not 403 here).
    period = _period()
    if cloud():
        user = scope().user_id
        with connect() as conn:
            if idempotency_key:
                inserted = conn.execute("""INSERT INTO public.mm_usage_requests(user_id,feature_key,period_key,idempotency_key)
                    VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING idempotency_key""",
                    (user, feature, period, idempotency_key)).fetchone()
                if not inserted:
                    conn.rollback()
                    return {"provider": provider_mode(), "feature": feature, "plan": ent["effective_plan"], "already_reserved": True}
            row = conn.execute("""INSERT INTO public.mm_usage_counters(user_id,feature_key,period_key,consumed)
              VALUES(%s,%s,%s,1) ON CONFLICT(user_id,feature_key,period_key)
              DO UPDATE SET consumed=public.mm_usage_counters.consumed+1, updated_at=now()
              WHERE public.mm_usage_counters.consumed < %s RETURNING consumed""", (user, feature, period, limit)).fetchone()
            if not row:
                conn.rollback()
                raise CommerceError("QUOTA_EXCEEDED", f"Your {PLANS[ent['effective_plan']]['name']} plan has reached its {feature} allowance.", 429)
            conn.commit()
    else:
        with _usage_lock:
            state = _local()
            usage = state.setdefault("usage", {}).setdefault(period, {})
            requests = state.setdefault("usage_requests", {}).setdefault(period, {})
            request_key = f"{feature}:{idempotency_key}" if idempotency_key else ""
            if request_key and request_key in requests:
                return {"provider": provider_mode(), "feature": feature, "plan": ent["effective_plan"], "already_reserved": True}
            current = int(usage.get(feature, 0))
            if current >= limit:
                raise CommerceError("QUOTA_EXCEEDED", f"Your {PLANS[ent['effective_plan']]['name']} plan has reached its {feature} allowance.", 429)
            usage[feature] = current + 1
            if request_key:
                requests[request_key] = True
            _save_local(state)
    return {"provider": provider_mode(), "feature": feature, "plan": ent["effective_plan"]}


def _pepper() -> bytes:
    value = get_settings().promo_hmac_pepper
    if not value:
        raise CommerceError("PROMOS_NOT_CONFIGURED", "Promo redemption is not configured.", 503)
    return value.encode()


def _code_hmac(code: str) -> str:
    return hmac.new(_pepper(), code.strip().upper().encode(), hashlib.sha256).hexdigest()


def _encrypt_promo_code(code: str) -> tuple[bytes, bytes]:
    """Keep recoverable admin codes encrypted; redemption still uses the HMAC."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    ciphertext = AESGCM(_encryption_key()).encrypt(
        nonce, code.encode(), b"mindmesh-promo-code-v1"
    )
    return ciphertext, nonce


def _decrypt_promo_code(ciphertext: bytes, nonce: bytes) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        return AESGCM(_encryption_key()).decrypt(
            nonce, ciphertext, b"mindmesh-promo-code-v1"
        ).decode()
    except CommerceError:
        raise
    except Exception as exc:
        raise CommerceError(
            "PROMO_CODE_UNAVAILABLE",
            "This promo code cannot be decrypted. Check the server encryption key.",
            503,
        ) from exc


def _promo_campaign_id(item: dict) -> str:
    """Return the campaign id, inferring historical batches from their shared metadata."""
    if item.get("campaign_id"):
        return str(item["campaign_id"])
    batch_fields = (
        "campaign_name", "kind", "allowed_plans", "duration_hours", "status",
        "starts_at", "redeem_until", "max_total_redemptions", "max_per_user",
    )
    signature = json.dumps(
        {field: item.get(field) for field in batch_fields},
        sort_keys=True,
        separators=(",", ":"),
    )
    return "legacy-" + hashlib.sha256(signature.encode()).hexdigest()[:24]


def _require_admin() -> None:
    if entitlement()["role"] not in {"owner", "admin"}:
        raise CommerceError("FORBIDDEN", "Admin access is required.", 403)


def _audit(action: str, target: str = "", details: dict | None = None) -> None:
    if cloud():
        with connect() as conn:
            conn.execute("INSERT INTO public.mm_admin_audit_logs(actor_id,action,target_id,details) VALUES(%s,%s,%s,%s)", (scope().user_id, action, target, json.dumps(details or {})))
            conn.commit()


def create_promo(payload: dict) -> dict:
    _require_admin()
    allowed = sorted(set(payload.get("allowed_plans", [])))
    if not allowed or any(p not in PLANS for p in allowed):
        raise CommerceError("INVALID_POLICY", "Choose one or more valid plan grants.")
    duration = int(payload.get("duration_hours", 0))
    if not 1 <= duration <= 8760:
        raise CommerceError("INVALID_POLICY", "Duration must be from one hour to one year.")
    mode = payload.get("code_mode") or ("individual" if payload.get("max_total_redemptions") == 1 else "general")
    if mode not in {"individual", "general"}:
        raise CommerceError("INVALID_POLICY", "Choose individual or general promo codes.")
    count = int(payload.get("code_count", 1)) if mode == "individual" else 1
    if not 1 <= count <= 500:
        raise CommerceError("INVALID_POLICY", "Create between 1 and 500 individual codes at a time.")
    supplied_code = payload.get("code", "").strip().upper()
    if supplied_code and count != 1:
        raise CommerceError("INVALID_CODE", "A custom code can only be used when creating one promo.")
    max_total = 1 if mode == "individual" else payload.get("max_total_redemptions")
    if mode == "general" and max_total is None:
        raise CommerceError("INVALID_POLICY", "General promo codes need a total redemption limit.")
    if mode == "general" and int(max_total) < 2:
        raise CommerceError("INVALID_POLICY", "A general shared code needs a limit of at least two redemptions. Use an individual code for one-time access.")
    codes = [supplied_code or (
        f"MM-{allowed[0].upper()}-" + secrets.token_hex(7).upper()
    ) for _ in range(count)]
    if any(len(code) < 12 or len(code) > 80 for code in codes):
        raise CommerceError("INVALID_CODE", "Promo codes must be 12 to 80 characters.")
    campaign_id = str(uuid.uuid4())
    encrypted_codes = [_encrypt_promo_code(code) for code in codes]
    if not cloud():
        state = _local_promos()
        known = {item.get("code_hmac") for item in state["promos"]}
        hashes = [_code_hmac(code) for code in codes]
        if len(set(hashes)) != len(hashes) or any(value in known for value in hashes):
            raise CommerceError("DUPLICATE_CODE", "That promo code already exists.", 409)
        for code, code_hash, (ciphertext, nonce) in zip(codes, hashes, encrypted_codes):
            state["promos"].append({
                "id": secrets.token_hex(16), "campaign_id": campaign_id,
                "code_hmac": code_hash, "preview_prefix": code[:6] + "…",
                "encrypted_code": base64.b64encode(ciphertext).decode(),
                "encrypted_code_nonce": base64.b64encode(nonce).decode(),
                "campaign_name": payload.get("campaign_name", "Campaign")[:120],
                "description": payload.get("description", "")[:500], "kind": payload.get("kind", "plan_grant"),
                "allowed_plans": allowed, "duration_hours": duration, "status": "active",
                "starts_at": _now().isoformat(), "redeem_until": payload.get("redeem_until") or None,
                "max_total_redemptions": max_total,
                "max_per_user": 1,
                "redemptions": [],
            })
        _save_local_promos(state)
        return {"id": state["promos"][-count]["id"], "campaign_id": campaign_id, "code": codes[0], "codes": codes, "code_mode": mode}
    ids = []
    hashes = [_code_hmac(code) for code in codes]
    if len(set(hashes)) != len(hashes):
        raise CommerceError("DUPLICATE_CODE", "Generated duplicate codes. Try again.", 409)
    with connect() as conn:
        for code, code_hash, (ciphertext, nonce) in zip(codes, hashes, encrypted_codes):
            row = conn.execute("""INSERT INTO public.mm_promo_codes(campaign_id,code_hmac,preview_prefix,encrypted_code,encrypted_code_nonce,campaign_name,description,kind,allowed_plans,duration_hours,redeem_until,max_total_redemptions,max_per_user,created_by)
              VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s) RETURNING id::text""", (campaign_id, code_hash, code[:6] + "…", ciphertext, nonce, payload.get("campaign_name", "Campaign")[:120], payload.get("description", "")[:500], payload.get("kind", "plan_grant"), allowed, duration, payload.get("redeem_until") or None, max_total, scope().user_id)).fetchone()
            ids.append(row[0])
        conn.commit()
    _audit("promo.created", ids[0], {"campaign": payload.get("campaign_name", "Campaign"), "code_count": count, "code_mode": mode})
    return {"id": ids[0], "campaign_id": campaign_id, "code": codes[0], "codes": codes, "code_mode": mode}


def list_promos() -> list[dict]:
    _require_admin()
    if not cloud():
        return [{"id": item["id"], "campaign_id": _promo_campaign_id(item), "code_available": bool(item.get("encrypted_code") and item.get("encrypted_code_nonce")), "prefix": item["preview_prefix"], "campaign_name": item["campaign_name"],
                 "kind": item["kind"], "allowed_plans": item["allowed_plans"], "duration_hours": item["duration_hours"],
                 "code_mode": "individual" if item.get("max_total_redemptions") == 1 else "general",
                 "status": item["status"], "starts_at": item["starts_at"], "redeem_until": item.get("redeem_until"),
                 "max_total_redemptions": item.get("max_total_redemptions"), "redemptions": len(item.get("redemptions", []))}
                for item in _local_promos()["promos"]]
    with connect() as conn:
        rows = conn.execute("""SELECT p.id::text,p.campaign_id::text,(p.encrypted_code IS NOT NULL AND p.encrypted_code_nonce IS NOT NULL),p.preview_prefix,p.campaign_name,p.kind,p.allowed_plans,p.duration_hours,p.status,p.starts_at,p.redeem_until,p.max_total_redemptions,count(r.id)
          FROM public.mm_promo_codes p LEFT JOIN public.mm_promo_redemptions r ON r.promo_id=p.id GROUP BY p.id ORDER BY p.created_at DESC""").fetchall()
    return [{"id":r[0],"campaign_id":r[1],"code_available":r[2],"prefix":r[3],"campaign_name":r[4],"kind":r[5],"allowed_plans":r[6],"duration_hours":r[7],"code_mode":"individual" if r[11] == 1 else "general","status":r[8],"starts_at":r[9].isoformat(),"redeem_until":r[10].isoformat() if r[10] else None,"max_total_redemptions":r[11],"redemptions":r[12]} for r in rows]


def get_promo_codes(campaign_id: str) -> list[dict]:
    _require_admin()
    if not cloud():
        rows = [item for item in _local_promos()["promos"] if _promo_campaign_id(item) == campaign_id]
        if not rows:
            raise CommerceError("PROMO_NOT_FOUND", "Campaign not found.", 404)
        if any(not item.get("encrypted_code") or not item.get("encrypted_code_nonce") for item in rows):
            raise CommerceError("PROMO_CODES_NOT_RECOVERABLE", "Codes for this older campaign were not saved in recoverable form. Create a new campaign to view its codes later.", 409)
        return [{"code": _decrypt_promo_code(base64.b64decode(item["encrypted_code"]), base64.b64decode(item["encrypted_code_nonce"])),
                 "redemptions": len(item.get("redemptions", [])), "limit": item.get("max_total_redemptions"), "status": item.get("status", "active")} for item in rows]
    with connect() as conn:
        rows = conn.execute("""SELECT p.encrypted_code,p.encrypted_code_nonce,p.status,p.max_total_redemptions,count(r.id)
          FROM public.mm_promo_codes p LEFT JOIN public.mm_promo_redemptions r ON r.promo_id=p.id
          WHERE p.campaign_id=%s GROUP BY p.id ORDER BY p.created_at,p.id""", (campaign_id,)).fetchall()
    if not rows:
        raise CommerceError("PROMO_NOT_FOUND", "Campaign not found.", 404)
    if any(row[0] is None or row[1] is None for row in rows):
        raise CommerceError("PROMO_CODES_NOT_RECOVERABLE", "Codes for this older campaign were not saved in recoverable form. Create a new campaign to view its codes later.", 409)
    return [{"code": _decrypt_promo_code(bytes(row[0]), bytes(row[1])), "redemptions": row[4], "limit": row[3], "status": row[2]} for row in rows]


def preview_promo(code: str) -> dict:
    if not cloud():
        item = next((p for p in _local_promos()["promos"] if hmac.compare_digest(p.get("code_hmac", ""), _code_hmac(code))), None)
        if not item:
            raise CommerceError("INVALID_CODE", "That promo code is not valid.")
        if item.get("status") != "active":
            raise CommerceError("REVOKED", "That promo code is unavailable.")
        now = _now()
        if item.get("redeem_until") and item["redeem_until"] <= now.isoformat():
            raise CommerceError("EXPIRED", "That promo code has expired.")
        if scope().user_id in item.get("redemptions", []):
            raise CommerceError("REDEEMED", "You have already redeemed this promo.", 409)
        if item.get("max_total_redemptions") and len(item.get("redemptions", [])) >= int(item["max_total_redemptions"]):
            raise CommerceError("CAP_REACHED", "That promo campaign has reached capacity.")
        return {"promo_id": item["id"], "campaign_name": item["campaign_name"], "kind": item["kind"], "allowed_plans": item["allowed_plans"], "duration_hours": item["duration_hours"]}
    with connect() as conn:
        row = conn.execute("SELECT id::text,campaign_name,kind,allowed_plans,duration_hours,status,starts_at,redeem_until,max_total_redemptions FROM public.mm_promo_codes WHERE code_hmac=%s", (_code_hmac(code),)).fetchone()
        if not row:
            raise CommerceError("INVALID_CODE", "That promo code is not valid.")
        count = conn.execute("SELECT count(*) FROM public.mm_promo_redemptions WHERE promo_id=%s", (row[0],)).fetchone()[0]
        already_redeemed = conn.execute("SELECT 1 FROM public.mm_promo_redemptions WHERE promo_id=%s AND user_id=%s", (row[0], scope().user_id)).fetchone()
    if row[5] != "active":
        raise CommerceError("REVOKED", "That promo code is unavailable.")
    now = _now()
    if row[6] > now:
        raise CommerceError("NOT_YET_ACTIVE", "That promo code is not active yet.")
    if row[7] and row[7] <= now:
        raise CommerceError("EXPIRED", "That promo code has expired.")
    if already_redeemed:
        raise CommerceError("REDEEMED", "You have already redeemed this promo.", 409)
    if row[8] and count >= row[8]:
        raise CommerceError("CAP_REACHED", "That promo campaign has reached capacity.")
    return {"promo_id": row[0], "campaign_name": row[1], "kind": row[2], "allowed_plans": row[3], "duration_hours": row[4]}


def redeem_promo(code: str, selected_plan: str) -> dict:
    preview = preview_promo(code)
    if selected_plan not in preview["allowed_plans"]:
        raise CommerceError("NOT_ELIGIBLE", "Select a plan offered by this promo.")
    user = scope().user_id
    if not cloud():
        user = scope().user_id
        from datetime import timedelta
        with _promo_lock:
            data = _local_promos()
            item = next((p for p in data["promos"] if p["id"] == preview["promo_id"]), None)
            if not item or item.get("status") != "active":
                raise CommerceError("REVOKED", "That promo code is unavailable.")
            now = _now()
            if item.get("redeem_until") and datetime.fromisoformat(item["redeem_until"]) <= now:
                raise CommerceError("EXPIRED", "That promo code has expired.")
            redemptions = item.setdefault("redemptions", [])
            if user in redemptions:
                raise CommerceError("REDEEMED", "You have already redeemed this promo.", 409)
            cap = item.get("max_total_redemptions")
            if cap is not None and len(redemptions) >= int(cap):
                raise CommerceError("CAP_REACHED", "That promo campaign has reached capacity.")
            redemptions.append(user)
            _save_local_promos(data)
            state = _local()
            expires_at = (now + timedelta(hours=item["duration_hours"])).isoformat()
            state.setdefault("grants", []).append({"id": secrets.token_hex(16), "plan": selected_plan,
                                                     "cohort": "beta_tester" if item["kind"] == "beta_grant" else None,
                                                     "expires_at": expires_at, "revoked": False})
            _save_local(state)
        return {"effective_plan": entitlement()["effective_plan"], "expires_at": expires_at, "message": "Promo applied to your account."}
    with connect() as conn:
        try:
            row = conn.execute("SELECT id,duration_hours,kind,status,starts_at,redeem_until,max_total_redemptions,allowed_plans FROM public.mm_promo_codes WHERE id=%s FOR UPDATE", (preview["promo_id"],)).fetchone()
            if not row or row[3] != "active":
                raise CommerceError("REVOKED", "That promo code is unavailable.")
            now = _now()
            if row[4] > now:
                raise CommerceError("NOT_YET_ACTIVE", "That promo code is not active yet.")
            if row[5] and row[5] <= now:
                raise CommerceError("EXPIRED", "That promo code has expired.")
            if selected_plan not in row[7]:
                raise CommerceError("NOT_ELIGIBLE", "Select a plan offered by this promo.")
            if conn.execute("SELECT 1 FROM public.mm_promo_redemptions WHERE promo_id=%s AND user_id=%s", (row[0], user)).fetchone():
                raise CommerceError("REDEEMED", "You have already redeemed this promo.", 409)
            count = conn.execute("SELECT count(*) FROM public.mm_promo_redemptions WHERE promo_id=%s", (row[0],)).fetchone()[0]
            if row[6] is not None and count >= row[6]:
                raise CommerceError("CAP_REACHED", "That promo campaign has reached capacity.")
            redemption = conn.execute("INSERT INTO public.mm_promo_redemptions(promo_id,user_id,chosen_plan) VALUES(%s,%s,%s) RETURNING id", (row[0], user, selected_plan)).fetchone()
            grant = conn.execute("""INSERT INTO public.mm_access_grants(user_id,promo_id,redemption_id,plan_key,cohort,expires_at)
              VALUES(%s,%s,%s,%s,%s,now() + (%s || ' hours')::interval) RETURNING expires_at""", (user, row[0], redemption[0], selected_plan, "beta_tester" if row[2] == "beta_grant" else None, row[1])).fetchone()
            conn.commit()
        except CommerceError:
            conn.rollback()
            raise
        except Exception as exc:
            conn.rollback()
            if "unique" in str(exc).lower():
                raise CommerceError("REDEEMED", "You have already redeemed this promo.", 409) from None
            raise
    return {"effective_plan": entitlement()["effective_plan"], "expires_at": grant[0].isoformat(), "message": "Promo applied to your account."}


def _encryption_key() -> bytes:
    raw = get_settings().byok_encryption_key
    if not raw:
        raise CommerceError("BYOK_NOT_CONFIGURED", "Secure provider-key storage is not configured.", 503)
    try:
        key = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    except Exception as exc:
        raise CommerceError("BYOK_NOT_CONFIGURED", "Provider-key encryption is misconfigured.", 503) from exc
    if len(key) != 32:
        raise CommerceError("BYOK_NOT_CONFIGURED", "Provider-key encryption requires a 32-byte key.", 503)
    return key


def _encrypt(value: str) -> tuple[bytes, bytes]:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    return AESGCM(_encryption_key()).encrypt(nonce, value.encode(), scope().user_id.encode()), nonce


def _decrypt(ciphertext: bytes, nonce: bytes) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        return AESGCM(_encryption_key()).decrypt(
            nonce, ciphertext, scope().user_id.encode()
        ).decode()
    except CommerceError:
        raise
    except Exception as exc:
        raise CommerceError(
            "CREDENTIAL_UNAVAILABLE",
            "The saved provider credential could not be decrypted. Reconnect the key.",
            503,
        ) from exc


async def validate_provider_key(provider: str, key: str) -> None:
    endpoints = {
        "groq": ("https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {key}"}),
        "gemini": ("https://generativelanguage.googleapis.com/v1beta/models", {"x-goog-api-key": key}),
        "openai": ("https://api.openai.com/v1/models", {"Authorization": f"Bearer {key}"}),
        "anthropic": ("https://api.anthropic.com/v1/models", {"x-api-key": key, "anthropic-version": "2023-06-01"}),
        "mistral": ("https://api.mistral.ai/v1/models", {"Authorization": f"Bearer {key}"}),
    }
    if provider not in endpoints:
        raise CommerceError("UNSUPPORTED_PROVIDER", "Unsupported provider.")
    url, headers = endpoints[provider]
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url, headers=headers)
    except httpx.HTTPError as exc:
        raise CommerceError("PROVIDER_UNAVAILABLE", "Could not reach the provider. Try again shortly.", 503) from exc
    if response.status_code in {401, 403}:
        raise CommerceError("INVALID_KEY", "The provider rejected that key.")
    if response.status_code >= 400:
        raise CommerceError("PROVIDER_UNAVAILABLE", "The provider could not validate the key.", 503)


async def save_provider_key(provider: str, key: str) -> dict:
    if len(key.strip()) < 12:
        raise CommerceError("INVALID_KEY", "Enter a valid provider API key.")
    await validate_provider_key(provider, key.strip())
    ciphertext, nonce = _encrypt(key.strip())
    if cloud():
        with connect() as conn:
            conn.execute("""INSERT INTO public.mm_ai_credentials(user_id,provider,ciphertext,nonce,key_version,last4,status,verified_at)
              VALUES(%s,%s,%s,%s,'v1',%s,'verified',now()) ON CONFLICT(user_id,provider) DO UPDATE SET ciphertext=excluded.ciphertext,nonce=excluded.nonce,key_version='v1',last4=excluded.last4,status='verified',verified_at=now(),updated_at=now()""", (scope().user_id,provider,ciphertext,nonce,key.strip()[-4:]))
            conn.commit()
    else:
        state = _local()
        state.setdefault("credentials", {})[provider] = {
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "key_version": "v1",
            "last4": key.strip()[-4:],
            "status": "verified",
            "verified_at": _now().isoformat(),
        }
        _save_local(state)
    return {"provider": provider, "masked_key": "••••" + key.strip()[-4:], "status":"verified", "verified_at": _now().isoformat()}


def list_provider_keys() -> list[dict]:
    if cloud():
        with connect() as conn:
            rows = conn.execute("SELECT provider,last4,status,verified_at,updated_at FROM public.mm_ai_credentials WHERE user_id=%s", (scope().user_id,)).fetchall()
        return [{"provider":r[0],"masked_key":"••••"+r[1],"status":r[2],"verified_at":r[3].isoformat() if r[3] else None,"updated_at":r[4].isoformat()} for r in rows]
    return [{"provider":provider,"masked_key":"••••"+row["last4"],"status":row["status"],"verified_at":row.get("verified_at")} for provider,row in _local().get("credentials",{}).items()]


async def list_provider_models(provider: str, capability: str = "llm") -> list[dict[str, str]]:
    """List models available to the current user's connected provider key."""
    supported = {
        "groq": {"llm", "transcription"},
        "gemini": {"llm", "embeddings"},
        "openai": {"llm", "transcription"},
        "anthropic": {"llm"},
        "mistral": {"llm"},
    }
    if provider not in supported or capability not in supported[provider]:
        raise CommerceError("UNSUPPORTED_CAPABILITY", "This provider does not support the selected capability.")
    key = provider_secret(provider)
    endpoints = {
        "groq": ("https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {key}"}),
        "gemini": ("https://generativelanguage.googleapis.com/v1beta/models", {"x-goog-api-key": key}),
        "openai": ("https://api.openai.com/v1/models", {"Authorization": f"Bearer {key}"}),
        "anthropic": ("https://api.anthropic.com/v1/models", {"x-api-key": key, "anthropic-version": "2023-06-01"}),
        "mistral": ("https://api.mistral.ai/v1/models", {"Authorization": f"Bearer {key}"}),
    }
    url, headers = endpoints[provider]
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise CommerceError("MODEL_LIST_UNAVAILABLE", "Could not retrieve models from your provider.", 503) from None
    if provider in {"groq", "openai", "mistral"}:
        entries = payload.get("data", [])
        if capability == "transcription":
            return [
                {"id": str(item["id"]), "name": str(item["id"])}
                for item in entries
                if isinstance(item, dict) and item.get("id")
                and any(marker in str(item["id"]).lower() for marker in ("whisper", "transcrib"))
            ]
        return [
            {"id": str(item["id"]), "name": str(item.get("id", ""))}
            for item in entries
            if isinstance(item, dict) and item.get("id")
            and (item.get("active") is not False)
            and capability == "llm"
            and (
                (provider == "mistral" and (item.get("capabilities") or {}).get("completion_chat") is True)
                or (provider != "mistral" and capability == "llm" and not any(
                    marker in str(item["id"]).lower()
                    for marker in ("whisper", "transcrib", "embed", "moderation", "guard", "tts")
                ))
            )
        ]
    if provider == "anthropic":
        return [
            {"id": str(item["id"]), "name": str(item.get("display_name") or item["id"])}
            for item in payload.get("data", [])
            if isinstance(item, dict) and item.get("id")
        ]
    entries = payload.get("models", [])
    method = "generateContent" if capability == "llm" else "embedContent" if capability == "embeddings" else ""
    return [
        {
            "id": str(item["name"]).removeprefix("models/"),
            "name": str(item.get("displayName") or item["name"]).removeprefix("models/"),
        }
        for item in entries
        if isinstance(item, dict) and item.get("name")
        and method in (item.get("supportedGenerationMethods") or [])
    ]


def provider_secret(provider: str) -> str:
    """Decrypt a connected key only for the current authenticated user."""
    if provider not in {"groq", "gemini", "openai", "anthropic", "mistral"}:
        raise CommerceError("UNSUPPORTED_PROVIDER", "Unsupported provider.")
    if cloud():
        with connect() as conn:
            row = conn.execute(
                "SELECT ciphertext,nonce,key_version FROM public.mm_ai_credentials WHERE user_id=%s AND provider=%s",
                (scope().user_id, provider),
            ).fetchone()
        if not row:
            raise CommerceError("MISSING_KEY", f"Connect your {provider.title()} key first.")
        ciphertext, nonce, key_version = row
    else:
        row = _local().get("credentials", {}).get(provider, {})
        if not row.get("ciphertext") or not row.get("nonce"):
            raise CommerceError("MISSING_KEY", f"Connect your {provider.title()} key first.")
        ciphertext = base64.b64decode(row["ciphertext"])
        nonce = base64.b64decode(row["nonce"])
        key_version = row.get("key_version", "v1")
    if key_version != "v1":
        raise CommerceError("CREDENTIAL_UNAVAILABLE", "This credential uses an unsupported encryption version.", 503)
    return _decrypt(ciphertext, nonce)


def provider_route(purpose: str) -> dict | None:
    """Resolve the current user’s provider; never use platform AI credentials."""
    preference = next(
        (item for item in provider_preferences() if item["purpose"] == purpose),
        None,
    )
    if not preference or preference["mode"] != "byok":
        raise CommerceError("BYOK_REQUIRED", f"Connect and select your own provider for {purpose} in AI Providers.", 409)
    if not preference.get("model"):
        raise CommerceError("MODEL_REQUIRED", "Select a model for your connected provider before using BYOK.")
    return {**preference, "key": provider_secret(preference["provider"])}


def remove_provider_key(provider: str) -> None:
    if provider not in {"groq", "gemini", "openai", "anthropic", "mistral"}:
        raise CommerceError("UNSUPPORTED_PROVIDER", "Unsupported provider.")
    if cloud():
        with connect() as conn:
            conn.execute("DELETE FROM public.mm_ai_credentials WHERE user_id=%s AND provider=%s", (scope().user_id,provider))
            conn.execute("UPDATE public.mm_provider_preferences SET mode='managed',fallback_to_managed=false WHERE user_id=%s AND provider=%s", (scope().user_id,provider))
            conn.commit()
    else:
        state = _local()
        state.get("credentials",{}).pop(provider,None)
        for preference in state.get("preferences", {}).values():
            if preference.get("provider") == provider:
                preference["mode"] = "managed"
                preference["fallback_to_managed"] = False
        _save_local(state)


def set_preferences(preferences: list[dict]) -> list[dict]:
    valid = {"llm": {"groq", "gemini", "openai", "anthropic", "mistral"}, "embeddings": {"gemini"}, "transcription": {"groq"}}
    for item in preferences:
        purpose, mode, provider = item.get("purpose"), item.get("mode"), item.get("provider")
        if purpose not in valid or mode not in {"managed","byok"} or provider not in valid[purpose]:
            raise CommerceError("INVALID_PREFERENCES", "Invalid provider routing.")
        if item.get("fallback_to_managed"):
            raise CommerceError("INVALID_PREFERENCES", "Managed AI fallback is not available.")
        if purpose == "embeddings" and mode == "byok":
            settings = get_settings()
            if settings.embedding_provider != "gemini" or (item.get("model") or settings.embedding_model) != settings.embedding_model:
                raise CommerceError("EMBEDDING_MIGRATION_REQUIRED", "The embedding model must match the configured Gemini index. Re-indexing is required to change it.", 409)
        if mode == "byok" and provider not in {key["provider"] for key in list_provider_keys()}:
            raise CommerceError("MISSING_KEY", f"Connect your {provider.title()} key before enabling BYOK.")
        model = item.get("model") or _default_model(provider, purpose)
        if (mode == "byok" and not model) or len(model) > 120:
            raise CommerceError("INVALID_PREFERENCES", "Select a supported model for each AI capability.")
        item["model"] = model
    if cloud():
        with connect() as conn:
            for item in preferences:
                conn.execute("INSERT INTO public.mm_provider_preferences(user_id,purpose,mode,provider,fallback_to_managed,model) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(user_id,purpose) DO UPDATE SET mode=excluded.mode,provider=excluded.provider,fallback_to_managed=excluded.fallback_to_managed,model=excluded.model", (scope().user_id,item["purpose"],item["mode"],item["provider"],bool(item.get("fallback_to_managed",False)),item["model"]))
            conn.commit()
    else:
        state=_local()
        state["preferences"]={i["purpose"]:i for i in preferences}
        _save_local(state)
    return provider_preferences()


def provider_preferences() -> list[dict]:
    defaults = _default_provider_preferences()
    if cloud():
        with connect() as conn:
            rows=conn.execute("SELECT purpose,provider,mode,fallback_to_managed,model FROM public.mm_provider_preferences WHERE user_id=%s",(scope().user_id,)).fetchall()
        found={r[0]:{"purpose":r[0],"provider":r[1],"mode":r[2],"fallback_to_managed":r[3],"model":r[4]} for r in rows}
    else:
        found=_local().get("preferences",{})
    return [
        {
            **item,
            **found.get(item["purpose"], {}),
            "model": found.get(item["purpose"], {}).get("model") or _default_model(
                found.get(item["purpose"], {}).get("provider", item["provider"]), item["purpose"]
            ),
        }
        for item in defaults
    ]


def _default_provider_preferences() -> list[dict]:
    settings = get_settings()
    return [
        {"purpose": "llm", "provider": "groq", "mode": "managed", "fallback_to_managed": False, "model": _default_model("groq", "llm")},
        {"purpose": "embeddings", "provider": "gemini", "mode": "managed", "fallback_to_managed": False, "model": _default_model("gemini", "embeddings")},
        {"purpose": "transcription", "provider": "groq", "mode": "managed", "fallback_to_managed": False, "model": _default_model("groq", "transcription")},
    ]


def _default_model(provider: str, purpose: str) -> str:
    settings = get_settings()
    if purpose == "llm":
        return {"groq": settings.groq_model, "gemini": settings.gemini_llm_model}.get(provider, "")
    if purpose == "embeddings" and provider == "gemini":
        return settings.embedding_model
    if purpose == "transcription" and provider == "groq":
        return settings.groq_whisper_model
    return ""


def provider_mode() -> str:
    return "byok" if any(item["mode"] == "byok" for item in provider_preferences()) else "managed"

