import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

@pytest.fixture
def base_payload():
    return {
        "sku_id": "ML-BR-998234",
        "target_margin_percentage": 18.5,
        "max_ad_spend_per_click": 2.45,
        "competitor_tracking_interval_minutes": 15,
        "enable_auto_price_adjustment": True,
        "currency": "BRL"
    }

@pytest.fixture
def tenant_ctx():
    return {"access_token": "test_token_123"}

def test_calculate_buybox_win_probability_invariants(base_payload, tenant_ctx):
    """Test primary action with default payload and verify numeric invariants."""
    result = execute_action("calculate_buybox_win_probability", base_payload, tenant_ctx)
    
    assert result["sku_id"] == "ML-BR-998234"
    assert result["status"] == "optimized"
    assert isinstance(result["win_probability"], float)
    assert 0.0 <= result["win_probability"] <= 1.0

def test_secondary_actions_edge_cases(base_payload, tenant_ctx):
    """Test sync_competitor_price_velocity and audit_ad_spend_efficiency_threshold."""
    # Test sync action
    sync_res = execute_action("sync_competitor_price_velocity", base_payload, tenant_ctx)
    assert sync_res["velocity"] == "stable"
    assert "last_sync" in sync_res
    
    # Test audit action with high margin target
    high_margin_payload = base_payload.copy()
    high_margin_payload["target_margin_percentage"] = 99.9
    audit_res = execute_action("audit_ad_spend_efficiency_threshold", high_margin_payload, tenant_ctx)
    
    assert audit_res["efficiency_status"] == "NEGATIVE"
    assert isinstance(audit_res["net_margin"], float)
    assert audit_res["recommended_max_cpc"] == 6.00

def test_handle_webhook_integration(base_payload, tenant_ctx):
    """Test handle_webhook with valid event type."""
    event_type = "price.change_detected"
    result = handle_webhook(event_type, base_payload, tenant_ctx)
    
    assert result["handled"] is True
    assert result["event_type"] == event_type
    assert "timestamp" in result
    assert result["data"]["sku_id"] == "ML-BR-998234"
    assert "efficiency_status" in result["data"]

def test_invalid_sku_and_unknown_action(base_payload, tenant_ctx):
    """Test resilience against invalid SKU formats and unknown actions."""
    # Invalid SKU format
    bad_payload = base_payload.copy()
    bad_payload["sku_id"] = "INVALID-SKU-123"
    
    with pytest.raises(ValueError, match="Invalid SKU format"):
        execute_action("calculate_buybox_win_probability", bad_payload, tenant_ctx)
        
    # Unknown action
    res = execute_action("unknown_action_type", base_payload, tenant_ctx)
    assert res["error"] == "Unknown action"
    assert res["action"] == "unknown_action_type"

def test_webhook_unhandled_event(base_payload, tenant_ctx):
    """Test handle_webhook with unsupported event type."""
    result = handle_webhook("unsupported.event", base_payload, tenant_ctx)
    assert result["handled"] is False
    assert result["event_type"] == "unsupported.event"

def test_boundary_margin_calculation(base_payload, tenant_ctx):
    """Test audit efficiency at boundary conditions."""
    # Test with 0 margin target (should be POSITIVE)
    low_margin_payload = base_payload.copy()
    low_margin_payload["target_margin_percentage"] = 0
    res = execute_action("audit_ad_spend_efficiency_threshold", low_margin_payload, tenant_ctx)
    assert res["efficiency_status"] == "POSITIVE"

def test_webhook_payload_structure(base_payload, tenant_ctx):
    """Ensure webhook returns expected structure for valid events."""
    res = handle_webhook("order.created", base_payload, tenant_ctx)
    assert res["handled"] is True
    assert res["data"] == {} # order.created has no logic in handler.py yet