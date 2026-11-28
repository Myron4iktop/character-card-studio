/**
 * modelChoice.js — which provider and model a studio generates with, and the model lists behind the picker.
 *
 *   const { provider, model, setProvider, setModel } = useModelChoice("card", "card");
 *
 * The choice is remembered per studio (localStorage), so switching tabs, reloading or the first-run panel going away
 * no longer snaps the chip back to NanoGPT. With nothing remembered yet, the studio starts from its Config preset
 * (Config -> Model presets), and failing that from the first provider that has a key.
 */
import { useEffect, useRef, useState } from "react";
import { fetchModels, getPresets } from "./api";

export const PROVIDER_OPTIONS = [
  { value: "nanogpt", label: "NanoGPT" },
  { value: "openrouter", label: "OpenRouter" },
  { value: "local", label: "Local (OpenAI-compatible)" },
];

const storageKey = (scope) => `ccs-model-${scope}`;

function readChoice(scope) {
  try { return JSON.parse(localStorage.getItem(storageKey(scope)) || "null"); } catch { return null; }
}

function writeChoice(scope, choice) {
  try { localStorage.setItem(storageKey(scope), JSON.stringify(choice)); } catch { /* storage blocked: this session only */ }
}

export function useModelChoice(scope, presetKey = scope) {
  const [saved] = useState(() => readChoice(scope));
  const [provider, setProviderState] = useState(saved?.provider || "nanogpt");
  const [model, setModelState] = useState(saved?.model || "");
  const chosen = useRef(Boolean(saved?.provider));        // the user has picked: never override that
  const current = useRef({ provider: saved?.provider || "nanogpt", model: saved?.model || "" });

  useEffect(() => {
    if (chosen.current) return undefined;
    let live = true;
    (async () => {
      const presets = await getPresets().catch(() => null);
      const preset = presetKey ? presets?.[presetKey] : null;
      if (!live || chosen.current) return;
      if (preset?.model) {
        current.current = { provider: preset.provider || "nanogpt", model: preset.model };
        setProviderState(current.current.provider);
        setModelState(current.current.model);
        return;
      }
      const status = await fetch("/api/setup/status").then((r) => r.json()).catch(() => null);
      const ids = (status?.providers || []).map((p) => p.id);
      if (!live || chosen.current || !ids.length || ids.includes(current.current.provider)) return;
      current.current = { provider: ids[0], model: "" };
      setProviderState(ids[0]);
      setModelState("");
    })();
    return () => { live = false; };
  }, [presetKey]);

  function setProvider(next) {
    chosen.current = true;
    current.current = { provider: next, model: "" };      // a model id belongs to its provider
    setProviderState(next);
    setModelState("");
    writeChoice(scope, current.current);
  }

  function setModel(next) {
    chosen.current = true;
    current.current = { ...current.current, model: next };
    setModelState(next);
    writeChoice(scope, current.current);
  }

  return { provider, model, setProvider, setModel };
}

// ---------------------------------------------------------------------------------------------------------------
// Model lists, cached per provider for the session (all pickers share them).

const CACHE_MS = 10 * 60 * 1000;
const cache = {};          // provider -> { list, at } | { promise }

export function loadModelList(provider, force = false) {
  const hit = cache[provider];
  if (!force && hit?.list && Date.now() - hit.at < CACHE_MS) return Promise.resolve(hit.list);
  if (!force && hit?.promise) return hit.promise;
  const promise = fetchModels(provider).then(
    (list) => { cache[provider] = { list: list || [], at: Date.now() }; return cache[provider].list; },
    (e) => { delete cache[provider]; throw e; },
  );
  cache[provider] = { promise };
  return promise;
}

/**
 * Quick picks shown above the list. Each tier names model ids in order of preference; a tier shows only when the
 * provider's own list has one of them, so the picks are always real ids for that provider.
 */
export const MODEL_TIERS = [
  { key: "fast", label: "FAST", note: "cheap, quick", ids: ["deepseek-v4.1-flash-1017", "deepseek-v4.1-flash"] },
  { key: "better", label: "BETTER", note: "stronger", ids: ["gemini-4-hydrogen"] },
  { key: "best", label: "BEST", note: "most capable, pricey", ids: ["gemini-4-carbon"] },
];

export function resolveTiers(list) {
  if (!list?.length) return [];
  const ids = list.map((m) => ({ m, id: String(m.id).toLowerCase() }));
  return MODEL_TIERS.map((tier) => {
    for (const want of tier.ids) {
      // whole id or vendor/want: "…-flash" must not pick up "…-flash-1017", nor ":batch" variants
      const hit = ids.find(({ id }) => id === want || id.endsWith(`/${want}`));
      if (hit) return { ...tier, model: hit.m };
    }
    return null;
  }).filter(Boolean);
}
