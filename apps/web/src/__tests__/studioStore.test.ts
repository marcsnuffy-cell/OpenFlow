import { beforeEach, describe, expect, it } from 'vitest';
import { useStudioStore } from '../store/useStudioStore';
import type { NodeSpec } from '../types/openflow';

const mockSpec: NodeSpec = {
  type: 'data.text_format',
  name: 'Text Formatter',
  category: 'data',
  description: 'Formats text',
  icon: 'Type',
  color: '#34D399',
  inputs: [{ id: 'in', label: 'In' }],
  outputs: [{ id: 'out', label: 'Out' }],
  fields: [{ name: 'template', label: 'Template', type: 'text', required: true, default: 'hi', placeholder: '', description: '', options: [] }],
  credential_provider: null,
  permissions: [],
  is_optional: false,
  source: 'builtin',
  version: '0.1.0',
};

describe('useStudioStore', () => {
  beforeEach(() => {
    useStudioStore.getState().loadWorkflowData({
      id: 'wf-1',
      name: 'Test Flow',
      description: '',
      tags: [],
      isActive: false,
      definition: { nodes: [], edges: [], groups: [] },
    });
  });

  it('supports adding nodes, undo/redo, and copy/paste', () => {
    const store = useStudioStore.getState();
    const id1 = store.addNodeFromSpec(mockSpec, { x: 100, y: 120 });
    expect(useStudioStore.getState().nodes).toHaveLength(1);
    expect(useStudioStore.getState().nodes[0].data.config.template).toBe('hi');

    useStudioStore.getState().setSelectedNodeId(id1);
    useStudioStore.getState().copySelected();
    useStudioStore.getState().pasteClipboard();
    expect(useStudioStore.getState().nodes).toHaveLength(2);

    useStudioStore.getState().undo();
    expect(useStudioStore.getState().nodes).toHaveLength(1);

    useStudioStore.getState().redo();
    expect(useStudioStore.getState().nodes).toHaveLength(2);
  });
});
