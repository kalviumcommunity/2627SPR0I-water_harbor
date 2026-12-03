import test from 'node:test';
import assert from 'node:assert/strict';

import { summarizeBlocks } from '../src/lib/blockSummary.js';

test('summarizeBlocks handles empty campus locations with no blocks', () => {
  const emptyResult = summarizeBlocks({
    campusLocations: [],
    waterPoints: [],
  });
  assert.deepEqual(emptyResult, {
    blocks: [],
    unassigned: null,
    totals: { blocks: 0, waterPoints: 0 },
  });

  // When water points exist without any block locations, they roll into unassigned
  const withStandalonePoints = summarizeBlocks({
    campusLocations: [
      { id: 10, parent_id: null, location_type: 'building', name: 'Central Library', is_active: true },
    ],
    waterPoints: [
      { id: 1, name: 'Lib Cooler', campus_location_id: 10, is_active: true },
      { id: 2, name: 'Gate Tap', campus_location_id: null, is_active: true },
    ],
    activeReportsMap: new Map([[1, { id: 99, status: 'reported_unavailable' }]]),
    resolvedReportsMap: new Map(),
  });

  assert.deepEqual(withStandalonePoints.blocks, []);
  assert.deepEqual(withStandalonePoints.totals, { blocks: 0, waterPoints: 2 });
  assert.deepEqual(withStandalonePoints.unassigned, {
    id: 'other',
    name: 'Other locations',
    total: 2,
    resolved: 0,
    reported: 1,
    noReport: 1,
  });
});

test('summarizeBlocks aggregates water points inside nested buildings, floors, and areas under a block', () => {
  const campusLocations = [
    { id: 1, parent_id: null, location_type: 'campus', name: 'Main Campus', is_active: true },
    { id: 2, parent_id: 1, location_type: 'block', name: 'Block B', is_active: true },
    { id: 3, parent_id: 1, location_type: 'block', name: 'Block A', is_active: true },
    { id: 4, parent_id: 3, location_type: 'building', name: 'Science Annex', is_active: true },
    { id: 5, parent_id: 4, location_type: 'floor', name: 'Floor 2', is_active: true },
    { id: 6, parent_id: 5, location_type: 'indoor_area', name: 'West Corridor', is_active: true },
  ];

  const waterPoints = [
    { id: 101, name: 'Direct Block A Cooler', campus_location_id: 3, is_active: true },
    { id: 102, name: 'Annex Building Fountain', campus_location_id: 4, is_active: true },
    { id: 103, name: 'Deep Corridor Filler', campus_location_id: 6, is_active: true },
    { id: 104, name: 'Block B Lobby Cooler', campus_location_id: 2, is_active: true },
  ];

  const activeReportsMap = new Map([[102, { id: 501, status: 'reported_unavailable' }]]);
  const resolvedReportsMap = new Map([[103, { id: 502, status: 'staff_confirmed_resolved' }]]);

  const result = summarizeBlocks({
    campusLocations,
    waterPoints,
    activeReportsMap,
    resolvedReportsMap,
  });

  // Sorted deterministically by block name: Block A before Block B
  assert.deepEqual(
    result.blocks.map((b) => b.name),
    ['Block A', 'Block B']
  );
  assert.deepEqual(result.blocks[0], {
    id: 3,
    name: 'Block A',
    total: 3,
    resolved: 1,
    reported: 1,
    noReport: 1,
  });
  assert.deepEqual(result.blocks[1], {
    id: 2,
    name: 'Block B',
    total: 1,
    resolved: 0,
    reported: 0,
    noReport: 1,
  });
  assert.equal(result.unassigned, null);
});

test('summarizeBlocks groups water points with no block ancestor into Other locations', () => {
  const campusLocations = [
    { id: 1, parent_id: null, location_type: 'block', name: 'Block 1', is_active: true },
    { id: 2, parent_id: null, location_type: 'facility', name: 'Sports Ground', is_active: true },
  ];

  const waterPoints = [
    { id: 10, name: 'Block 1 Cooler', campus_location_id: 1, current_status: 'staff_confirmed_resolved' },
    { id: 11, name: 'Sports Cooler', campus_location_id: 2, current_status: 'operational' },
    { id: 12, name: 'Unlinked Dispenser', campus_location_id: null, current_status: 'reported_unavailable' },
    { id: 13, name: 'Inactive Dispenser', campus_location_id: null, is_active: false },
  ];

  const result = summarizeBlocks({ campusLocations, waterPoints });

  assert.equal(result.blocks.length, 1);
  assert.equal(result.blocks[0].total, 1);
  assert.equal(result.blocks[0].resolved, 1);
  assert.deepEqual(result.unassigned, {
    id: 'other',
    name: 'Other locations',
    total: 2,
    resolved: 0,
    reported: 1,
    noReport: 1,
  });
  assert.deepEqual(result.totals, { blocks: 1, waterPoints: 3 });
});

test('summarizeBlocks preserves blocks with zero water points and guarantees counts sum to total', () => {
  const campusLocations = [
    { id: 1, parent_id: null, location_type: 'block', name: 'Central Block', is_active: true },
    { id: 2, parent_id: null, location_type: 'block', name: 'Empty Block', is_active: true },
    { id: 3, parent_id: 1, location_type: 'floor', name: 'Floor 1', is_active: true },
  ];

  const waterPoints = [
    { id: 21, name: 'WP 1', campus_location_id: 3, current_status: 'reported_unavailable' },
    { id: 22, name: 'WP 2', campus_location_id: 3, current_status: 'staff_confirmed_resolved' },
    { id: 23, name: 'WP 3', campus_location_id: 1, current_status: 'operational' },
    { id: 24, name: 'WP 4', campus_location_id: null, current_status: 'operational' },
  ];

  const summary = summarizeBlocks({ campusLocations, waterPoints });

  const emptyBlock = summary.blocks.find((b) => b.name === 'Empty Block');
  assert.deepEqual(emptyBlock, {
    id: 2,
    name: 'Empty Block',
    total: 0,
    resolved: 0,
    reported: 0,
    noReport: 0,
  });

  const allGroups = [
    ...summary.blocks,
    ...(summary.unassigned ? [summary.unassigned] : []),
  ];

  for (const group of allGroups) {
    assert.equal(
      group.resolved + group.reported + group.noReport,
      group.total,
      `Sub-counts for ${group.name} must sum to group.total`
    );
  }

  const summedWaterPoints = allGroups.reduce((acc, g) => acc + g.total, 0);
  assert.equal(summedWaterPoints, summary.totals.waterPoints);
  assert.equal(summary.totals.blocks, 2);
  assert.equal(summary.totals.waterPoints, 4);
});
