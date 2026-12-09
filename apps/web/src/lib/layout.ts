import type { Edge, Node } from '@xyflow/react';

/**
 * Deterministic left-to-right layered DAG auto-layout without heavy layout libraries.
 */
export function autoLayoutGraph(nodes: Node[], edges: Edge[]): Node[] {
  if (nodes.length === 0) return nodes;

  const incoming = new Map<string, number>();
  const outgoing = new Map<string, string[]>();

  for (const n of nodes) {
    incoming.set(n.id, 0);
    outgoing.set(n.id, []);
  }
  for (const e of edges) {
    if (incoming.has(e.target) && outgoing.has(e.source)) {
      incoming.set(e.target, (incoming.get(e.target) ?? 0) + 1);
      outgoing.get(e.source)!.push(e.target);
    }
  }

  const level = new Map<string, number>();
  const queue: string[] = [];

  for (const [id, deg] of incoming.entries()) {
    if (deg === 0) {
      level.set(id, 0);
      queue.push(id);
    }
  }

  while (queue.length > 0) {
    const curr = queue.shift()!;
    const currLevel = level.get(curr) ?? 0;
    for (const next of outgoing.get(curr) ?? []) {
      const nextLevel = Math.max(level.get(next) ?? 0, currLevel + 1);
      level.set(next, nextLevel);
      const rem = (incoming.get(next) ?? 1) - 1;
      incoming.set(next, rem);
      if (rem === 0) {
        queue.push(next);
      }
    }
  }

  // Fallback for cyclic or disconnected nodes
  for (const n of nodes) {
    if (!level.has(n.id)) {
      level.set(n.id, 0);
    }
  }

  const columns = new Map<number, Node[]>();
  for (const n of nodes) {
    const col = level.get(n.id) ?? 0;
    if (!columns.has(col)) columns.set(col, []);
    columns.get(col)!.push(n);
  }

  const xGap = 290;
  const yGap = 136;
  const positioned = new Map<string, { x: number; y: number }>();

  for (const [col, colNodes] of columns.entries()) {
    const startY = 80;
    colNodes.forEach((n, idx) => {
      positioned.set(n.id, {
        x: 60 + col * xGap,
        y: startY + idx * yGap,
      });
    });
  }

  return nodes.map((n) => ({
    ...n,
    position: positioned.get(n.id) ?? n.position,
  }));
}
