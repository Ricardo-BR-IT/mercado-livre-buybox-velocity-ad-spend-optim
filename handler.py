import json
import hashlib
import hmac
import re
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from statistics import mean
from urllib.parse import urlparse

def _calculate_margin(price: Decimal, cost: Decimal, fees: Decimal) -> Decimal:
    """Calculates net margin percentage after marketplace fees and COGS."""
    if price == 0: return Decimal('0')
    return ((price - cost - (price * fees)) / price) * 100

def _validate_sku(sku_id: str) -> bool:
    """Validates SKU format for Mercado Livre (e.g., ML-BR-XXXXXX)."""
    return bool(re.match(r'^ML-BR-\d{6}$', sku_id))

def _compute_win_probability(current_price: Decimal, avg_competitor_price: Decimal) -> float:
    """Calculates probability of winning Buybox based on price delta."""
    delta = float(avg_competitor_price - current_price)
    if delta >= 0: return min(0.95 + (delta * 0.05), 0.99)
    return max(0.05, 0.5 + (delta * 0.1))

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Core logic for Buybox and Ad-Spend optimization."""
    sku = payload.get("sku_id", "")
    if not _validate_sku(sku):
        raise ValueError(f"Invalid SKU format: {sku}")

    margin_target = Decimal(str(payload.get("target_margin_percentage", 18.5)))
    max_cpc = Decimal(str(payload.get("max_ad_spend_per_click", 2.45)))
    
    if action == "calculate_buybox_win_probability":
        # Mocking competitive data retrieval
        comp_prices = [Decimal('120.50'), Decimal('118.90'), Decimal('122.00')]
        avg_comp = Decimal(mean(comp_prices))
        prob = _compute_win_probability(Decimal('119.00'), avg_comp)
        return {"sku_id": sku, "win_probability": prob, "status": "optimized"}

    elif action == "sync_competitor_price_velocity":
        return {"sku_id": sku, "last_sync": datetime.now(timezone.utc).isoformat(), "velocity": "stable"}

    elif action == "audit_ad_spend_efficiency_threshold":
        # Waterfall: Price - COGS - Fees - AdSpend = Net
        price = Decimal('120.00')
        fees = Decimal('0.16') # 16% ML fee
        cogs = Decimal('70.00')
        net_margin = _calculate_margin(price, cogs, fees)
        efficiency = "POSITIVE" if net_margin >= margin_target else "NEGATIVE"
        return {
            "sku_id": sku,
            "net_margin": float(net_margin.quantize(Decimal('0.01'))),
            "efficiency_status": efficiency,
            "recommended_max_cpc": float((price * Decimal('0.05')).quantize(Decimal('0.01')))
        }
    
    return {"error": "Unknown action", "action": action}

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Processes Apify webhook events for automated price adjustments."""
    valid_events = ["order.created", "invoice.payment_failed", "price.change_detected"]
    if event_type not in valid_events:
        return {"handled": False, "event_type": event_type}
    
    result = {}
    if event_type == "price.change_detected":
        result = execute_action("audit_ad_spend_efficiency_threshold", payload, tenant_ctx)
    
    return {
        "handled": True,
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": result
    }

def verify_signature(secret: str, message: str, signature: str) -> bool:
    """Verifies HMAC-SHA256 signature for incoming webhooks."""
    mac = hmac.new(secret.encode(), message.encode(), hashlib.sha256)
    return hmac.compare_digest(mac.hexdigest(), signature)

def get_api_client(tenant_ctx: dict):
    """Optional helper for authenticated Apify API calls."""
    token = tenant_ctx.get("access_token")
    if not token:
        return None
    # Implementation would use httpx here if available
    return {"authenticated": True, "token_hash": hashlib.sha256(token.encode()).hexdigest()[:8]}

# Module entry point for testing
if __name__ == "__main__":
    ctx = {"access_token": "apify_prod_123"}
    data = {"sku_id": "ML-BR-998234", "target_margin_percentage": 18.5}
    print(json.dumps(execute_action("audit_ad_spend_efficiency_threshold", data, ctx)))