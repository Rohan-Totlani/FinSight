from src import llm_wrapper


def test_local_fallback_summarize():
    """Test local fallback when neither Gemini nor OpenRouter keys are set."""
    text = "Acme Corp\nPrice: $100\nMarket Cap: $1B\nSome other details."
    # Ensure no API keys are set so local fallback is used
    from src import config
    config.cfg.gemini_api_key = None
    config.cfg.openrouter_api_key = None
    
    out = llm_wrapper.summarize(text, "Summarize")
    assert "summary" in out
    assert "parsed" in out
    assert out["parsed"]["company_name"] == "Acme Corp"
