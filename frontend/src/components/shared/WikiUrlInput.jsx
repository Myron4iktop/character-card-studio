/**
 * WikiUrlInput.jsx — the "Paste a wiki URL" box, with suggestions while typing.
 *
 *   "under"                              -> Undertale Wiki, Underworld Wiki, ... (pick one: https://undertale.fandom.com/wiki/)
 *   "https://undertale.fandom.com/wiki/san" -> Sans, Papyrus, ...                 (pick one: the page's URL)
 *
 * Pasting a full URL works as before; suggestions only help get there. Backed by GET /api/wiki/suggest.
 */
import { useEffect, useRef, useState } from "react";

export default function WikiUrlInput({ value, onChange, onSubmit, placeholder = "Paste a wiki URL or type a wiki's name",
  style = {}, inputStyle = {}, ariaLabel = "Wiki URL" }) {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [busy, setBusy] = useState(false);
  const seq = useRef(0);
  const timer = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  function ask(q) {
    clearTimeout(timer.current);
    const mine = ++seq.current;
    if (q.trim().length < 2) { setItems([]); setBusy(false); return; }
    setBusy(true);
    timer.current = setTimeout(async () => {
      try {
        const r = await fetch(`/api/wiki/suggest?q=${encodeURIComponent(q)}`);
        const data = await r.json();
        if (mine !== seq.current) return;                  // a newer keystroke already asked
        setItems(data.suggestions || []);
        setActive(-1);
      } catch {
        if (mine === seq.current) setItems([]);
      } finally {
        if (mine === seq.current) setBusy(false);
      }
    }, 280);
  }

  function edit(next) {
    onChange(next);
    setOpen(true);
    ask(next);
  }

  function choose(item) {
    onChange(item.value);
    if (item.kind === "wiki") {
      // a wiki: stay in the box, ready for the page name
      setItems([]);
      setOpen(true);
      requestAnimationFrame(() => {
        const el = inputRef.current;
        if (el) { el.focus(); el.setSelectionRange(item.value.length, item.value.length); }
      });
    } else {
      setItems([]);
      setOpen(false);
    }
  }

  function onKeyDown(e) {
    if (open && items.length && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      e.preventDefault();
      setActive((i) => (e.key === "ArrowDown" ? Math.min(items.length - 1, i + 1) : Math.max(-1, i - 1)));
    } else if (e.key === "Enter") {
      if (open && active >= 0 && items[active]) { e.preventDefault(); choose(items[active]); }
      else if (onSubmit) { e.preventDefault(); setOpen(false); onSubmit(); }
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  const showList = open && (items.length > 0);
  return (
    <div style={{ position: "relative", minWidth: 0, ...style }}>
      <input
        ref={inputRef}
        value={value}
        onChange={(e) => edit(e.target.value)}
        onFocus={() => { setOpen(true); if (value && !items.length) ask(value); }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        aria-label={ariaLabel}
        aria-autocomplete="list"
        aria-expanded={showList}
        autoCapitalize="off"
        autoCorrect="off"
        spellCheck={false}
        inputMode="url"
        style={{ width: "100%", boxSizing: "border-box", ...inputStyle }}
      />
      {busy && open && (
        <span aria-hidden="true" style={{ position: "absolute", right: 10, top: "50%", transform: "translateY(-50%)",
          fontSize: 11, color: "var(--signal-text-dim)", pointerEvents: "none" }}>…</span>
      )}
      {showList && (
        <div role="listbox" style={{ position: "absolute", top: "100%", left: 0, right: 0, zIndex: 600,
          background: "var(--signal-bg-panel)", border: "1px solid var(--signal-border)", borderTop: "none",
          maxHeight: "min(320px, 50vh)", overflowY: "auto", boxShadow: "0 6px 16px rgba(0,0,0,0.12)" }}>
          {items.map((item, i) => (
            <div key={item.value + i} role="option" aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()}            // keep focus in the box (a tap would blur it first)
              onClick={() => choose(item)}
              style={{ padding: "9px 12px", cursor: "pointer", borderBottom: "1px solid var(--signal-border)",
                background: i === active ? "var(--signal-bg-mid)" : "transparent", color: "var(--signal-text)", textAlign: "left" }}>
              <div style={{ fontSize: 13, fontWeight: 600 }}>{item.label}</div>
              {item.detail && <div style={{ fontSize: 10, opacity: 0.6, marginTop: 2 }}>{item.detail}</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
