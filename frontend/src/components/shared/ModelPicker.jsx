/**
 * ModelPicker.jsx — provider select plus a searchable model box, used by every studio.
 *
 *   <ModelPicker provider={provider} model={model} onProvider={setProvider} onModel={setModel} />
 *
 * Opening the box loads the provider's model list straight away (no "fetch" button) and keeps it for the session.
 * Typing filters it; anything typed can also be used as-is, for ids the list doesn't show. Empty means the
 * provider's default model (Config -> API Keys).
 */
import { useEffect, useMemo, useRef, useState } from "react";
import SelectMenu from "./SelectMenu";
import { PROVIDER_OPTIONS, loadModelList, resolveTiers } from "../../lib/modelChoice";

const SHOW_MAX = 150;
const NONE = [];        // a phone shouldn't render OpenRouter's 400+ rows at once: typing narrows it

function price(m) {
  const p = parseFloat(m.per_token);
  return Number.isFinite(p) && p > 0 ? `$${(p * 1_000_000).toFixed(2)}/M in` : "";
}

export default function ModelPicker({ provider, model, onProvider, onModel, t = {}, compact = false }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [lists, setLists] = useState({});            // provider -> list
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const boxRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => { if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("touchstart", away, { passive: true });
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", away);
      document.removeEventListener("touchstart", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  function load(prov, force = false) {
    setLoading(true);
    setError("");
    loadModelList(prov, force)
      .then((list) => setLists((all) => ({ ...all, [prov]: list })))
      .catch((e) => setError(e.message || String(e)))
      .finally(() => setLoading(false));
  }

  function openList() {
    setOpen(true);
    setQuery("");
    if (!lists[provider]) load(provider);       // opening the box is the fetch: no button
  }

  const list = lists[provider] || NONE;
  const tiers = useMemo(() => resolveTiers(list), [list]);
  const needle = query.trim().toLowerCase();
  const matches = needle
    ? list.filter((m) => m.id.toLowerCase().includes(needle) || String(m.name || "").toLowerCase().includes(needle))
    : list;
  const exact = needle && list.some((m) => m.id.toLowerCase() === needle);

  function pick(id) {
    onModel(id);
    setQuery("");
    setOpen(false);
  }

  const row = (active) => ({
    padding: "9px 12px", cursor: "pointer", borderBottom: "1px solid var(--signal-border)",
    background: active ? "var(--signal-btn-active-bg)" : "transparent",
    color: active ? "var(--signal-btn-active-text)" : "var(--signal-text)",
  });
  const dim = { padding: "10px 12px", color: "var(--signal-text-dim)", fontSize: 12 };

  return (
    <div style={{ display: "flex", flexDirection: compact ? "row" : "column", gap: 8, minWidth: 0, width: "100%" }}>
      <SelectMenu label="Provider" value={provider} onChange={(v) => { onProvider(v); setQuery(""); setError(""); if (open && !lists[v]) load(v); }}
        options={PROVIDER_OPTIONS} width={240}
        style={{ padding: "10px 10px", border: "1px solid var(--signal-border)", background: "var(--signal-bg-field)",
          color: "var(--signal-text)", font: "inherit", display: "inline-flex", justifyContent: "space-between",
          gap: 8, fontWeight: 400, letterSpacing: "0.04em", textAlign: "left", ...(compact ? { width: "auto" } : { width: "100%" }) }} />

      <div ref={boxRef} style={{ position: "relative", flex: 1, minWidth: 0 }}>
        <div style={{ display: "flex", border: "1px solid var(--signal-border)", background: "var(--signal-bg-field)" }}>
          <input
            value={open ? query : (model || "")}
            onChange={(e) => setQuery(e.target.value)}
            onFocus={() => { if (!open) openList(); }}
            onKeyDown={(e) => { if (e.key === "Enter" && needle) { e.preventDefault(); pick(matches.length === 1 ? matches[0].id : query.trim()); } }}
            placeholder={open ? (t.searchModels || "Search models…") : (t.defaultModelHint || "Default model — tap to choose")}
            aria-label="Model"
            style={{ flex: 1, padding: "10px 10px", border: "none", background: "transparent", color: "var(--signal-text)",
              fontFamily: "inherit", fontSize: "inherit", outline: "none", minWidth: 0 }}
          />
          <button type="button" aria-label={open ? "Close model list" : "Open model list"} onClick={() => (open ? setOpen(false) : openList())}
            style={{ padding: "0 12px", border: "none", borderLeft: "1px solid var(--signal-border)",
              background: "var(--signal-bg-panel)", cursor: "pointer", color: "var(--signal-text)", fontSize: 12 }}>
            {open ? "▴" : "▾"}
          </button>
        </div>

        {open && (
          // In the page flow, not floating: inside the chip's panel a floating list was clipped by the panel
          <div role="listbox" style={{ background: "var(--signal-bg-panel)", border: "1px solid var(--signal-border)",
            borderTop: "none", maxHeight: "min(360px, 50vh)", overflowY: "auto", overscrollBehavior: "contain" }}>
            {loading && <div style={dim}>Loading {provider === "openrouter" ? "OpenRouter" : provider === "nanogpt" ? "NanoGPT" : "local"} models…</div>}
            {error && (
              <div style={{ ...dim, color: "var(--signal-error, #a33)" }}>
                {error}{" "}
                <button type="button" onClick={() => load(provider, true)} style={{ font: "inherit", textDecoration: "underline",
                  background: "none", border: "none", color: "inherit", cursor: "pointer", padding: 0 }}>Retry</button>
              </div>
            )}

            {!needle && (
              <div role="option" aria-selected={!model} onClick={() => pick("")} style={row(!model)}>
                <div style={{ fontSize: 13, fontWeight: 600 }}>Provider default</div>
                <div style={{ fontSize: 10, opacity: 0.6, marginTop: 2 }}>the model set in CONFIG → API Keys</div>
              </div>
            )}

            {!needle && tiers.length > 0 && (
              <>
                <div style={{ ...dim, padding: "8px 12px 4px", letterSpacing: "0.12em", fontSize: 10 }}>SUGGESTED</div>
                {tiers.map((tier) => (
                  <div key={tier.key} role="option" aria-selected={model === tier.model.id} onClick={() => pick(tier.model.id)}
                    style={row(model === tier.model.id)}>
                    <div style={{ fontSize: 13, fontWeight: 600, display: "flex", gap: 8, alignItems: "baseline", flexWrap: "wrap" }}>
                      <span style={{ fontSize: 10, letterSpacing: "0.14em", opacity: 0.75 }}>{tier.label}</span>
                      <span>{tier.model.name || tier.model.id}</span>
                    </div>
                    <div style={{ fontSize: 10, opacity: 0.6, marginTop: 2, display: "flex", gap: 8, flexWrap: "wrap" }}>
                      <span>{tier.note}</span>{price(tier.model) && <span>{price(tier.model)}</span>}
                    </div>
                  </div>
                ))}
                {list.length > 0 && <div style={{ ...dim, padding: "8px 12px 4px", letterSpacing: "0.12em", fontSize: 10 }}>ALL {list.length} MODELS</div>}
              </>
            )}

            {needle && !exact && (
              <div role="option" aria-selected="false" onClick={() => pick(query.trim())} style={row(false)}>
                <div style={{ fontSize: 13 }}>Use “{query.trim()}”</div>
                <div style={{ fontSize: 10, opacity: 0.6, marginTop: 2 }}>as a model id, as typed</div>
              </div>
            )}

            {matches.slice(0, SHOW_MAX).map((m) => (
              <div key={m.id} role="option" aria-selected={model === m.id} onClick={() => pick(m.id)} style={row(model === m.id)}>
                <div style={{ fontSize: 13, fontWeight: 600 }}>{m.name || m.id}</div>
                <div style={{ fontSize: 10, opacity: 0.55, marginTop: 2, display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <span>{m.id}</span>
                  {m.context && <span>{(m.context / 1000).toFixed(0)}k ctx</span>}
                  {price(m) && <span>{price(m)}</span>}
                </div>
              </div>
            ))}
            {matches.length > SHOW_MAX && <div style={dim}>{matches.length - SHOW_MAX} more — keep typing to narrow it down</div>}
            {!loading && !error && list.length > 0 && needle && matches.length === 0 && <div style={dim}>No model matches “{query.trim()}”.</div>}
          </div>
        )}
      </div>
    </div>
  );
}
