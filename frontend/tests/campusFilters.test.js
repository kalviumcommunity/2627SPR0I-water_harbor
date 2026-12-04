import test from 'node:test';
import assert from 'node:assert/strict';

import {
  filterWaterPointsStructured,
  getFloorFilterOptions,
} from '../src/lib/locationFilters.js';

function buildCampusFixture() {
  const locations = [];
  const waterPoints = [];
  let locId = 1;
  let wpId = 1;

  for (let b = 1; b <= 6; b += 1) {
    const blockId = locId++;
    const blockName = `Block ${b}`;
    locations.push({ id: blockId, parent_id: null, location_type: 'block', name: blockName, is_active: true });
    for (const floorName of ['Floor 1', 'Floor 2']) {
      const floorId = locId++;
      locations.push({ id: floorId, parent_id: blockId, location_type: 'floor', name: floorName, is_active: true });
      waterPoints.push({
        id: wpId++,
        name: `${blockName} - ${floorName} Water Point`,
        location: `${blockName}, ${floorName}`,
        building: blockName,
        type: 'dispenser',
        campus_location_id: floorId,
        is_active: true,
        location_path: [
          { id: blockId, name: blockName, location_type: 'block' },
          { id: floorId, name: floorName, location_type: 'floor' },
        ],
      });
    }
  }

  for (const fac of [
    'Canteen',
    'Library',
    'Sports Ground',
    'Auditorium',
    'Administration Office',
    'Devdan Hall',
  ]) {
    const facId = locId++;
    locations.push({ id: facId, parent_id: null, location_type: 'facility', name: fac, is_active: true });
    waterPoints.push({
      id: wpId++,
      name: `${fac} Water Point`,
      location: fac,
      building: fac,
      type: 'dispenser',
      campus_location_id: facId,
      is_active: true,
      location_path: [{ id: facId, name: fac, location_type: 'facility' }],
    });
  }

  return { locations, waterPoints };
}

test('exact 18-station campus filters: Block 1 + Floor 1, Library, and standalone facility floor scoping', () => {
  const { locations, waterPoints } = buildCampusFixture();
  assert.equal(waterPoints.length, 18);

  const block1 = locations.find((l) => l.name === 'Block 1');
  const library = locations.find((l) => l.name === 'Library');

  // Default: all 18 stations
  const all = filterWaterPointsStructured({ waterPoints, campusLocations: locations });
  assert.equal(all.length, 18);

  // Block 1 + Floor 1 -> exactly 1 station
  const b1f1 = filterWaterPointsStructured({
    waterPoints,
    campusLocations: locations,
    selectedBlockId: String(block1.id),
    selectedFloorId: 'floor 1',
  });
  assert.equal(b1f1.length, 1);
  assert.equal(b1f1[0].name, 'Block 1 - Floor 1 Water Point');

  // Library facility -> exactly 1 station
  const libOnly = filterWaterPointsStructured({
    waterPoints,
    campusLocations: locations,
    selectedBuildingId: String(library.id),
  });
  assert.equal(libOnly.length, 1);
  assert.equal(libOnly[0].name, 'Library Water Point');

  // Standalone facility has NO floor options (no fabricated floors)
  const libFloors = getFloorFilterOptions(locations, 'ALL', String(library.id));
  assert.deepEqual(libFloors, []);

  // Block 1 has exactly Floor 1 and Floor 2
  const b1Floors = getFloorFilterOptions(locations, String(block1.id), 'ALL');
  assert.deepEqual(
    b1Floors.map((f) => f.label),
    ['Floor 1', 'Floor 2']
  );

  // Search works across water-point name and location
  const searchDevdan = filterWaterPointsStructured({
    waterPoints,
    campusLocations: locations,
    searchQuery: 'Devdan',
  });
  assert.equal(searchDevdan.length, 1);
  assert.equal(searchDevdan[0].name, 'Devdan Hall Water Point');

  // "Other locations" (OTHER) shows ONLY the 6 standalone facilities and excludes Blocks 1-6
  const otherLocations = filterWaterPointsStructured({
    waterPoints,
    campusLocations: locations,
    selectedBlockId: 'OTHER',
  });
  assert.equal(otherLocations.length, 6);
  assert.deepEqual(
    otherLocations.map((wp) => wp.building),
    [
      'Canteen',
      'Library',
      'Sports Ground',
      'Auditorium',
      'Administration Office',
      'Devdan Hall',
    ]
  );
  assert.equal(
    otherLocations.some((wp) => /^Block \d+/.test(wp.name)),
    false
  );
  assert.deepEqual(getFloorFilterOptions(locations, 'OTHER', 'ALL'), []);
});
