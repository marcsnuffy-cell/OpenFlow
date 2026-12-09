import { describe, expect, it } from 'vitest';
import type { Edge, Node } from '@xyflow/react';
import { autoLayoutGraph } from '../lib/layout';

describe('autoLayoutGraph', () => {
  it('lays out a branching DAG left-to-right in distinct columns', () => {
    const nodes: Node[] = [
      { id: 'a', position: { x: 0, y: 0 }, data: {} },
      { id: 'b', position: { x: 0, y: 0 }, data: {} },
      { id: 'c', position: { x: 0, y: 0 }, data: {} },
      { id: 'd', position: { x: 0, y: 0 }, data: {} },
    ];
    const edges: Edge[] = [
      { id: 'e1', source: 'a', target: 'b' },
      { id: 'e2', source: 'a', target: 'c' },
      { id: 'e3', source: 'b', target: 'd' },
      { id: 'e4', source: 'c', target: 'd' },
    ];

    const laid = autoLayoutGraph(nodes, edges);
    const byId = Object.fromEntries(laid.map((n) => [n.id, n.position]));
    expect(byId.a.x).toBeLessThan(byId.b.x);
    expect(byId.b.x).toBe(byId.c.x);
    expect(byId.b.y).not.toBe(byId.c.y);
    expect(byId.b.x).toBeLessThan(byId.d.x);
  });
});
