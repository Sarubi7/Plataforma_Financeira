"use client";

import { useSyncExternalStore } from "react";

/** Seleção de ativos "marcados" nas telas de Consenso/Oportunidades, para criar uma
 * carteira a partir deles. Compartilhada entre páginas via localStorage (sobrevive à
 * navegação entre /consenso e /oportunidades), sem depender de uma lib de estado global. */
export interface SelectedAsset {
  ticker: string;
  name: string;
  price: number | null;
}

const KEY = "pif:selected-assets";

const EMPTY = new Map<string, SelectedAsset>();

let cache = EMPTY;
let hydrated = false;
const listeners = new Set<() => void>();

function hydrate() {
  if (hydrated || typeof window === "undefined") return;
  hydrated = true;
  try {
    const raw = window.localStorage.getItem(KEY);
    if (raw) cache = new Map((JSON.parse(raw) as SelectedAsset[]).map((a) => [a.ticker, a]));
  } catch {
    // localStorage indisponível ou corrompido — segue com seleção vazia
  }
}

function persist() {
  try {
    window.localStorage.setItem(KEY, JSON.stringify([...cache.values()]));
  } catch {
    // ignora (ex.: modo privado sem storage)
  }
}

function notify() {
  persist();
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void) {
  hydrate();
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function getSnapshot() {
  hydrate();
  return cache;
}

export function toggleAssetSelection(asset: SelectedAsset) {
  hydrate();
  const next = new Map(cache);
  if (next.has(asset.ticker)) next.delete(asset.ticker);
  else next.set(asset.ticker, asset);
  cache = next;
  notify();
}

export function removeFromAssetSelection(ticker: string) {
  hydrate();
  const next = new Map(cache);
  next.delete(ticker);
  cache = next;
  notify();
}

export function clearAssetSelection() {
  cache = EMPTY;
  notify();
}

export function useAssetSelection() {
  const map = useSyncExternalStore(subscribe, getSnapshot, () => EMPTY);
  return {
    items: [...map.values()],
    count: map.size,
    has: (ticker: string) => map.has(ticker),
  };
}
