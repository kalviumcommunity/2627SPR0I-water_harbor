import { getDescendantLocationIds } from './locationFilters.js';

/**
 * Resolves a water point's public status bucket using the exact precedence
 * AppContext uses for `stats`: server-computed `current_status` first,
 * falling back to `activeReportsMap`, then `resolvedReportsMap`, else `noReport`.
 */
export function getWaterPointSummaryStatus(
  waterPoint,
  activeReportsMap,
  resolvedReportsMap
) {
  const status =
    waterPoint?.current_status ||
    (activeReportsMap?.has?.(waterPoint?.id)
      ? 'reported_unavailable'
      : resolvedReportsMap?.has?.(waterPoint?.id)
      ? 'staff_confirmed_resolved'
      : 'operational');

  if (status === 'reported_unavailable') {
    return 'reported';
  }
  if (status === 'staff_confirmed_resolved') {
    return 'resolved';
  }
  return 'noReport';
}

function summarizeGroup(id, name, points, activeReportsMap, resolvedReportsMap) {
  let resolved = 0;
  let reported = 0;
  let noReport = 0;

  for (const wp of points) {
    const bucket = getWaterPointSummaryStatus(
      wp,
      activeReportsMap,
      resolvedReportsMap
    );
    if (bucket === 'reported') {
      reported += 1;
    } else if (bucket === 'resolved') {
      resolved += 1;
    } else {
      noReport += 1;
    }
  }

  return {
    id,
    name,
    total: points.length,
    resolved,
    reported,
    noReport,
  };
}

/**
 * Pure, deterministic helper summarizing active water points per campus block.
 * - Blocks are active `campusLocations` entries with `location_type === 'block'`, sorted by name.
 * - A water point belongs to a block if its `campus_location_id` is that block or any descendant.
 * - Water points without a block ancestor are grouped into `unassigned` ("Other locations"), or `null` if none.
 */
export function summarizeBlocks({
  campusLocations = [],
  waterPoints = [],
  activeReportsMap = new Map(),
  resolvedReportsMap = new Map(),
} = {}) {
  const safeLocations = Array.isArray(campusLocations) ? campusLocations : [];
  const activePoints = (Array.isArray(waterPoints) ? waterPoints : []).filter(
    (wp) => wp && wp.is_active !== false
  );

  const rawBlocks = safeLocations
    .filter((loc) => loc && loc.location_type === 'block' && loc.is_active !== false)
    .sort((a, b) =>
      String(a.name || '').localeCompare(String(b.name || ''), undefined, {
        numeric: true,
        sensitivity: 'base',
      })
    );

  const assignedPointIds = new Set();

  const blocks = rawBlocks.map((block) => {
    const descendantIds =
      getDescendantLocationIds(safeLocations, block.id) || new Set([Number(block.id)]);

    const blockPoints = activePoints.filter((wp) => {
      if (assignedPointIds.has(wp.id)) return false;
      const locId = wp.campus_location_id != null ? Number(wp.campus_location_id) : null;
      if (locId != null && descendantIds.has(locId)) {
        assignedPointIds.add(wp.id);
        return true;
      }
      return false;
    });

    return summarizeGroup(
      block.id,
      block.name,
      blockPoints,
      activeReportsMap,
      resolvedReportsMap
    );
  });

  const unassignedPoints = activePoints.filter((wp) => !assignedPointIds.has(wp.id));
  const unassigned =
    unassignedPoints.length > 0
      ? summarizeGroup(
          'other',
          'Other locations',
          unassignedPoints,
          activeReportsMap,
          resolvedReportsMap
        )
      : null;

  return {
    blocks,
    unassigned,
    totals: {
      blocks: blocks.length,
      waterPoints: activePoints.length,
    },
  };
}
