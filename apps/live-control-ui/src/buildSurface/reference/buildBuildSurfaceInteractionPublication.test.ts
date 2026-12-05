import { expect, it } from 'vitest';
import { buildBuildSurfaceInteractionPublication } from './buildBuildSurfaceInteractionPublication';
import { BUILD_FIND_EXISTING_TOOL_ID } from './buildReferenceIds';
it('retains canvas identity and independent tools when native World identity is unavailable', () => {
    const p = buildBuildSurfaceInteractionPublication({ documentId: 'doc', acceptedDocument: { documentId: 'doc', worldId: null }, referenceContext: null });
    expect(p.canvas?.workObject).toEqual({ kind: 'document', id: 'doc' });
    expect(p.tools.find(t => t.id === BUILD_FIND_EXISTING_TOOL_ID)?.availability.status).toBe('disabled');
    expect(p.tools).toHaveLength(3);
});
it('publishes only document-independent tools before document admission', () => {
    const p = buildBuildSurfaceInteractionPublication({ documentId: 'doc', acceptedDocument: null, referenceContext: null });
    expect(p.canvas).toBeNull();
    expect(p.tools).toHaveLength(2);
});
