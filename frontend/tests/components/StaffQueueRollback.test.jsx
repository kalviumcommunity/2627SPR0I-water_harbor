import { describe, it, expect } from 'vitest';
import { revertReportOptimisticUpdate } from '../../src/lib/reliability';

describe('StaffQueueRollback Granular Isolation (BL-4.7b)', () => {
  it('reverts only targeted report on failure without affecting other queue items', () => {
    const originalReports = [
      { id: 101, status: 'reported_unavailable', description: 'Leaking pipe' },
      { id: 102, status: 'reported_unavailable', description: 'Filter replacement' },
      { id: 103, status: 'reported_unavailable', description: 'No cooling' },
    ];

    // Optimistically resolve report 101:
    const optimisticallyUpdated = originalReports.map((r) =>
      r.id === 101 ? { ...r, status: 'staff_confirmed_resolved' } : r
    );

    // Another concurrent update happens to report 102 (e.g. assigned technician):
    const withConcurrentUpdate = optimisticallyUpdated.map((r) =>
      r.id === 102 ? { ...r, assigned_to: 'Tech Alpha' } : r
    );

    // Resolution of 101 fails (e.g. 409 conflict or network drop):
    // Granular rollback restores only report 101, preserving report 102's concurrent update:
    const rolledBack = revertReportOptimisticUpdate(
      withConcurrentUpdate,
      101,
      originalReports[0]
    );

    expect(rolledBack.find((r) => r.id === 101).status).toBe('reported_unavailable');
    expect(rolledBack.find((r) => r.id === 102).assigned_to).toBe('Tech Alpha');
    expect(rolledBack.find((r) => r.id === 103).status).toBe('reported_unavailable');
  });

  it('handles rollback gracefully if targeted report is no longer in queue', () => {
    const currentQueue = [
      { id: 202, status: 'reported_unavailable' },
    ];
    const originalItem = { id: 201, status: 'reported_unavailable' };

    const result = revertReportOptimisticUpdate(currentQueue, 201, originalItem);
    expect(result.length).toBe(1);
    expect(result[0].id).toBe(202);
  });
});
