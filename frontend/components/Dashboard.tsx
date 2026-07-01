"use client";

import { useEffect, useMemo, useRef, useState } from "react";

type AuditEntry = {
  timestamp: string;
  transactionId: string;
  senderBank: string;
  receiverBank: string;
  amount: number;
  raw: string;
};

type WsMessage =
  | { type: "entry"; data: AuditEntry }
  | { type: "error"; message: string };

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";
const WS_BASE =
  process.env.NEXT_PUBLIC_WS_BASE ?? "ws://localhost:8000";

const MAX_ENTRIES = 200;

function formatCurrency(value: number): string {
  return value.toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

export default function Dashboard() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  // Initial load from REST.
  useEffect(() => {
    let cancelled = false;
    fetch(`${API_BASE}/api/audit?limit=100`)
      .then((r) => r.json())
      .then((payload: { entries: AuditEntry[] }) => {
        if (cancelled) return;
        setEntries(payload.entries.reverse());
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(
          `Falha ao carregar log inicial: ${
            err instanceof Error ? err.message : String(err)
          }`
        );
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Live updates via WebSocket.
  useEffect(() => {
    let closedByUs = false;

    const open = () => {
      const ws = new WebSocket(`${WS_BASE}/ws/audit`);
      wsRef.current = ws;
      ws.onopen = () => {
        setConnected(true);
        setError(null);
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closedByUs) {
          setTimeout(open, 2000);
        }
      };
      ws.onerror = () => {
        setError("Erro de conexão com o WebSocket");
      };
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data) as WsMessage;
          if (msg.type === "entry") {
            setEntries((prev) => {
              const next = [msg.data, ...prev];
              return next.slice(0, MAX_ENTRIES);
            });
          } else if (msg.type === "error") {
            setError(msg.message);
          }
        } catch (e) {
          // ignore malformed frames
        }
      };
    };

    open();
    return () => {
      closedByUs = true;
      wsRef.current?.close();
    };
  }, []);

  const stats = useMemo(() => {
    const total = entries.length;
    const sum = entries.reduce((acc, e) => acc + e.amount, 0);
    const byBank = new Map<string, number>();
    for (const e of entries) {
      byBank.set(e.senderBank, (byBank.get(e.senderBank) ?? 0) + 1);
    }
    const topBank =
      [...byBank.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "—";
    return { total, sum, topBank, banks: byBank.size };
  }, [entries]);

  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <header className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Central Bank · PIX Monitor
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Serviço de Audit Logging — transações consumidas em tempo real
            do broker.
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-full border border-slate-700 bg-slate-900/60 px-3 py-1 text-sm">
          <span
            className={`inline-block h-2 w-2 rounded-full ${
              connected ? "bg-brand" : "bg-rose-500"
            }`}
          />
          {connected ? "Conectado ao stream" : "Desconectado"}
        </div>
      </header>

      {error && (
        <div className="mb-6 rounded-lg border border-rose-700/60 bg-rose-900/30 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <section className="mb-8 grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Transações exibidas" value={stats.total.toString()} />
        <StatCard
          label="Volume total"
          value={formatCurrency(stats.sum)}
        />
        <StatCard label="Bancos emissores" value={stats.banks.toString()} />
        <StatCard label="Maior emissor" value={stats.topBank} />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/50">
        <div className="border-b border-slate-800 px-4 py-3 text-sm font-semibold text-slate-300">
          Stream de transações (mais recentes primeiro)
        </div>
        <div className="max-h-[60vh] overflow-y-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-slate-900/80 text-left text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Transação</th>
                <th className="px-4 py-3">De</th>
                <th className="px-4 py-3">Para</th>
                <th className="px-4 py-3 text-right">Valor</th>
              </tr>
            </thead>
            <tbody>
              {entries.length === 0 && (
                <tr>
                  <td
                    colSpan={5}
                    className="px-4 py-10 text-center text-slate-500"
                  >
                    Aguardando transações...
                  </td>
                </tr>
              )}
              {entries.map((e, idx) => (
                <tr
                  key={`${e.transactionId}-${idx}`}
                  className="border-t border-slate-800/70 hover:bg-slate-800/40"
                >
                  <td className="px-4 py-2 font-mono text-xs text-slate-400">
                    {e.timestamp}
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">
                    {e.transactionId}
                  </td>
                  <td className="px-4 py-2">
                    <Badge>{e.senderBank}</Badge>
                  </td>
                  <td className="px-4 py-2">
                    <Badge tone="cyan">{e.receiverBank}</Badge>
                  </td>
                  <td className="px-4 py-2 text-right font-mono">
                    {formatCurrency(e.amount)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <footer className="mt-8 text-center text-xs text-slate-500">
        Trabalho de Sistemas Paralelos e Distribuídos — IFPE Campus Belo Jardim
      </footer>
    </main>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
      <div className="text-xs uppercase tracking-wider text-slate-400">
        {label}
      </div>
      <div className="mt-2 text-2xl font-semibold">{value}</div>
    </div>
  );
}

function Badge({
  children,
  tone = "emerald",
}: {
  children: React.ReactNode;
  tone?: "emerald" | "cyan";
}) {
  const cls =
    tone === "cyan"
      ? "bg-cyan-900/40 text-cyan-300 border-cyan-800/60"
      : "bg-emerald-900/40 text-emerald-300 border-emerald-800/60";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium ${cls}`}
    >
      {children}
    </span>
  );
}
