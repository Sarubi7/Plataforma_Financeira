"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { clsx } from "clsx";

type Item = {
  href: string;
  label: string;
  icon: string;
  ready?: boolean;
};

const NAV: { section: string; items: Item[] }[] = [
  {
    section: "Visão de mercado",
    items: [
      { href: "/", label: "Dashboard", icon: "▦", ready: true },
      { href: "/mercado", label: "Mercado", icon: "◴", ready: true },
    ],
  },
  {
    section: "Análise",
    items: [
      { href: "/empresas", label: "Empresas", icon: "▤", ready: true },
      { href: "/consenso", label: "Consenso de Mercado", icon: "◎", ready: true },
      { href: "/oportunidades", label: "Matriz de Oportunidades", icon: "✦", ready: true },
      { href: "/screener", label: "Screener", icon: "⚗", ready: true },
      { href: "/comparador", label: "Comparador", icon: "⇄", ready: true },
      { href: "/tecnico", label: "Análise Técnica", icon: "∿", ready: true },
    ],
  },
  {
    section: "Carteira",
    items: [
      { href: "/carteira", label: "Minha Carteira", icon: "◫", ready: true },
      { href: "/comparar-carteiras", label: "Comparar Carteiras", icon: "⇆", ready: true },
      { href: "/risco", label: "Risk Center", icon: "⚠", ready: true },
      { href: "/carteiras-modelo", label: "Carteira Quantitativa", icon: "★", ready: true },
      { href: "/carteiras-consultores", label: "Carteiras de Consultores", icon: "✎", ready: true },
      { href: "/watchlist", label: "Watchlist", icon: "☆", ready: true },
    ],
  },
  {
    section: "Sistema",
    items: [
      { href: "/status-dos-dados", label: "Status dos Dados", icon: "◉", ready: true },
      { href: "/metodologia", label: "Metodologia", icon: "∑", ready: true },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 border-r border-border-subtle bg-surface/40 lg:flex lg:flex-col">
      <div className="flex h-14 items-center gap-2 border-b border-border-subtle px-5">
        <span className="grid h-7 w-7 place-items-center rounded-md bg-accent text-sm font-bold text-white">
          P
        </span>
        <span className="text-sm font-semibold tracking-tight">
          PIF<span className="text-muted"> · Inteligência</span>
        </span>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4">
        {NAV.map((group) => (
          <div key={group.section} className="mb-5">
            <p className="px-2 pb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">
              {group.section}
            </p>
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const active =
                  item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(`${item.href}/`);
                const content = (
                  <span
                    className={clsx(
                      "flex items-center gap-2.5 rounded-md px-2 py-1.5 text-[13px] transition-colors",
                      active
                        ? "bg-accent-weak/60 text-primary"
                        : item.ready
                          ? "text-secondary hover:bg-surface-2 hover:text-primary"
                          : "cursor-default text-muted",
                    )}
                  >
                    <span className="w-4 text-center text-muted">{item.icon}</span>
                    <span className="flex-1 truncate">{item.label}</span>
                    {!item.ready && (
                      <span className="rounded bg-surface-2 px-1 py-0.5 text-[9px] uppercase text-muted">
                        em breve
                      </span>
                    )}
                  </span>
                );
                return (
                  <li key={item.href}>
                    {item.ready ? <Link href={item.href}>{content}</Link> : content}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <p className="border-t border-border-subtle px-5 py-3 text-[10px] leading-relaxed text-muted">
        Conteúdo informacional. Não constitui recomendação de investimento.
      </p>
    </aside>
  );
}
