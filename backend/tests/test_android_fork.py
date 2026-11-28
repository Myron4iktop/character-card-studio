"""Changes made in the Android fork: provider fallback at the API, the generation instructions box, defaults."""
import generator as G
import app as app_module


def _keys(monkeypatch, nano="", openr=""):
    monkeypatch.setenv("NANOGPT_API_KEY", nano)
    monkeypatch.setenv("OPENROUTER_API_KEY", openr)


def test_generate_without_a_provider_uses_the_configured_one(client, H, monkeypatch):
    """The UI used to fall back to NanoGPT, and so did the API: "Missing NANOGPT_API_KEY" for an OpenRouter user."""
    _keys(monkeypatch, openr="sk-or-test")
    seen = {}
    monkeypatch.setattr(app_module, "run_generate_job",
                        lambda job_id, source_id, provider, model, as_new=False, options=None:
                        seen.update(provider=provider, model=model, options=options))
    r = client.post("/api/generate/start", json={"source_id": 1}, headers=H)
    assert r.status_code == 200, r.get_json()
    for _ in range(50):
        if seen:
            break
        import time
        time.sleep(0.02)
    assert seen["provider"] == "openrouter"
    assert seen["model"] == "", "no model means the provider's own default, never NanoGPT's model id"


def test_instructions_reach_the_job(client, H, monkeypatch):
    _keys(monkeypatch, nano="sk-test")
    seen = {}
    monkeypatch.setattr(app_module, "run_generate_job",
                        lambda job_id, source_id, provider, model, as_new=False, options=None: seen.update(options=options))
    note = "Keep the lore, but she never lost her sight."
    client.post("/api/generate/start", json={"source_id": 1, "provider": "nanogpt", "instructions": note}, headers=H)
    import time
    for _ in range(50):
        if seen:
            break
        time.sleep(0.02)
    assert seen["options"]["instructions"] == note


def test_instructions_go_into_the_card_prompt_with_priority():
    note = "Make him left-handed."
    with_note = G.card_system_prompt({}, {"instructions": note})
    assert note in with_note and "AUTHOR'S INSTRUCTIONS" in with_note
    assert "AUTHOR'S INSTRUCTIONS" not in G.card_system_prompt({}, {})


def test_in_depth_check_does_not_undo_the_requested_change(monkeypatch):
    calls = []

    def fake_request(provider, model, user, system="", **kw):
        calls.append(system)
        if system.startswith("You check"):
            return {"fixes": {}, "issues": []}
        return {"name": "X", "description": "d", "personality": "p", "scenario": "s", "first_mes": "hi",
                "mes_example": "<START>", "tags": [], "structured_profile": {}}

    monkeypatch.setattr(G, "_request", fake_request)
    note = "She can see."
    G.generate_full_card({"normalized": {"title": "X"}}, "nanogpt", "", {"deep": True, "instructions": note})
    check = [s for s in calls if s.startswith("You check")]
    assert check and note in check[0] and "do NOT fix" in check[0]


def test_openrouter_default_is_not_gpt_4o():
    assert "gpt-4o" not in G.OPENROUTER_MODEL
    assert G.OPENROUTER_MODEL == "deepseek/deepseek-v4.1-flash-1017"
