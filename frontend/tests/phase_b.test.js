import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  WATER_POINT_TYPE_OPTIONS,
  LOCATION_TYPE_OPTIONS,
  formatWaterPointType,
  formatLocationPath,
  filterWaterPointsStructured,
  getFloorFilterOptions,
} from '../src/lib/locationFilters.js';
import { getReportPhotoUrl } from '../src/lib/api.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const srcDir = path.resolve(__dirname, '../src');

test('location breadcrumbs and block floor cascade use structured ancestors', () => {
  const campusLocations = [
    { id: 1, parent_id: null, location_type: 'block', name: 'Block 1' },
    { id: 2, parent_id: 1, location_type: 'floor', name: 'Floor 1' },
    { id: 3, parent_id: 1, location_type: 'floor', name: 'Floor 2' },
    { id: 4, parent_id: null, location_type: 'block', name: 'Block 2' },
    { id: 5, parent_id: 4, location_type: 'floor', name: 'Floor 1' },
  ];
  const byId = new Map(campusLocations.map((location) => [location.id, location]));

  assert.equal(
    buildLocationBreadcrumb(campusLocations[1], byId),
    'Block 1 › Floor 1'
  );
  assert.deepEqual(
    getFloorsForBlock(campusLocations, '1').map((floor) => floor.id),
    [2, 3]
  );
  assert.equal(getFloorsForBlock(campusLocations, 'ALL').length, 3);
});

test('structured location and category filters filter hierarchical water points accurately', () => {
  const campusLocations = [
    { id: 1, parent_id: null, location_type: 'campus', name: 'Main Campus', is_active: true },
    { id: 2, parent_id: 1, location_type: 'block', name: 'Block A', is_active: true },
    { id: 3, parent_id: 2, location_type: 'floor', name: 'Floor 1', is_active: true },
    { id: 4, parent_id: 3, location_type: 'indoor_area', name: 'East Wing', is_active: true },
    { id: 5, parent_id: 1, location_type: 'facility', name: 'Sports Complex', is_active: true },
  ];

  const waterPoints = [
    {
      id: 10,
      name: 'East Cooler',
      location: 'Near Lab 101',
      building: 'Block A',
      type: 'water_cooler',
      campus_location_id: 4,
      location_path: [
        { id: 1, name: 'Main Campus', location_type: 'campus' },
        { id: 2, name: 'Block A', location_type: 'block' },
        { id: 3, name: 'Floor 1', location_type: 'floor' },
        { id: 4, name: 'East Wing', location_type: 'indoor_area' },
      ],
      is_active: true,
    },
    {
      id: 11,
      name: 'Sports Purifier',
      location: 'Lobby',
      building: 'Sports Complex',
      type: 'purifier',
      campus_location_id: 5,
      location_path: [
        { id: 1, name: 'Main Campus', location_type: 'campus' },
        { id: 5, name: 'Sports Complex', location_type: 'facility' },
      ],
      is_active: true,
    },
    {
      id: 12,
      name: 'Deactivated Tap',
      location: 'Old Yard',
      building: 'Sports Complex',
      type: 'tap',
      campus_location_id: 5,
      is_active: false,
    },
  ];

  // Active-only excludes deactivated station
  const activeOnly = filterWaterPointsStructured({ waterPoints, campusLocations });
  assert.deepEqual(activeOnly.map((w) => w.id), [10, 11]);

  // Filter by block (ancestor of indoor_area #4)
  const inBlockA = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedBlockId: '2',
  });
  assert.deepEqual(inBlockA.map((w) => w.id), [10]);

  // Filter by standalone facility
  const inSports = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedBuildingId: '5',
  });
  assert.deepEqual(inSports.map((w) => w.id), [11]);

  // Filter by category/type
  const purifiers = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedType: 'purifier',
  });
  assert.deepEqual(purifiers.map((w) => w.id), [11]);

  // Formatting helpers
  assert.equal(formatWaterPointType('water_cooler'), 'Water Cooler');
  assert.equal(formatLocationPath(waterPoints[0]), 'Main Campus › Block A › Floor 1 › East Wing');
  assert.equal(WATER_POINT_TYPE_OPTIONS.length >= 6, true);
  assert.equal(LOCATION_TYPE_OPTIONS.length, 7);
});

test('getReportPhotoUrl resolves relative API photo paths safely', () => {
  assert.equal(getReportPhotoUrl(null), null);
  assert.equal(
    getReportPhotoUrl('/api/reports/7/photo').endsWith('/api/reports/7/photo'),
    true
  );
});

test('Phase B UI components preserve security boundaries and have no demo credentials', () => {
  const files = [
    'pages/DirectoryPage.jsx',
    'pages/ReportPage.jsx',
    'pages/StaffDashboard.jsx',
    'components/WaterPointCard.jsx',
    'components/staff/WaterPointManager.jsx',
    'components/staff/CampusLocationManager.jsx',
    'context/AppContext.jsx',
    'lib/api.js',
  ];

  for (const rel of files) {
    const content = fs.readFileSync(path.join(srcDir, rel), 'utf8');
    assert.equal(content.includes('campus-staff-key-2026'), false, `${rel} must not contain demo key`);
    assert.equal(/\blocalStorage\s*\./.test(content), false, `${rel} must not use localStorage`);
    assert.equal(content.includes('X-Staff-Key'), false, `${rel} must not use legacy X-Staff-Key`);
  }

  const staffDash = fs.readFileSync(path.join(srcDir, 'pages/StaffDashboard.jsx'), 'utf8');
  assert.equal(staffDash.includes('WaterPointManager'), true);
  assert.equal(staffDash.includes('CampusLocationManager'), true);
  assert.equal(staffDash.includes('claimReportAction'), true);
  assert.equal(staffDash.includes('getReportPhotoUrl'), true);
  assert.equal(staffDash.includes('isAssignedToMe'), true);

  const card = fs.readFileSync(path.join(srcDir, 'components/WaterPointCard.jsx'), 'utf8');
  assert.equal(card.includes("I've noticed this too"), true);
  // Student-facing card must not render private report photos or photo URLs
  assert.equal(card.includes('getReportPhotoUrl'), false);
  assert.equal(card.includes('photo_url'), false);
  assert.equal(card.includes('<img'), false);

  const reportPage = fs.readFileSync(path.join(srcDir, 'pages/ReportPage.jsx'), 'utf8');
  assert.equal(reportPage.includes('type="file"'), true);
  assert.equal(reportPage.includes('Optional: only authenticated facilities staff can view submitted photos'), true);
  assert.equal(reportPage.includes('faces or personal information'), true);
});

test('PRD status rules, admin unclaim UI, and 12-char staff key policy are enforced', () => {
  const card = fs.readFileSync(path.join(srcDir, 'components/WaterPointCard.jsx'), 'utf8');
  assert.equal(card.includes('Unknown / No Recent Report'), true);
  assert.equal(card.includes("statusLabel: 'Operational'"), false);
  assert.equal(card.includes("statusLabel: 'Working'"), false);

  const dirPage = fs.readFileSync(path.join(srcDir, 'pages/DirectoryPage.jsx'), 'utf8');
  assert.equal(dirPage.includes('Find working hydration stations'), false);
  assert.equal(dirPage.includes('Live availability status'), false);

  const staffDash = fs.readFileSync(path.join(srcDir, 'pages/StaffDashboard.jsx'), 'utf8');
  assert.equal(staffDash.includes('Admin Unclaim'), true);
  assert.equal(staffDash.includes('real-time'), false);
  assert.equal(staffDash.includes('All campus dispensers operational'), false);

  const accountMgr = fs.readFileSync(
    path.join(srcDir, 'components/staff/StaffAccountManager.jsx'),
    'utf8'
  );
  assert.equal(accountMgr.includes('minLength={12}'), true);
  assert.equal(accountMgr.includes('form.access_key.length < 12'), true);
});

test('floor filter deduplicates across blocks and composes with block, area, status, category, and search', () => {
  // 6 blocks x 2 floors + 1 indoor area under Block 2 Floor 1 + 1 standalone facility
  const campusLocations = [];
  const waterPoints = [];
  let locId = 1;
  let wpId = 1;
  const blockIds = {};
  let block2Floor1Id = null;

  for (let b = 1; b <= 6; b++) {
    const bId = locId++;
    blockIds[b] = bId;
    campusLocations.push({ id: bId, parent_id: null, location_type: 'block', name: `Block ${b}`, is_active: true });

    for (let f = 1; f <= 2; f++) {
      const fId = locId++;
      if (b === 2 && f === 1) block2Floor1Id = fId;
      campusLocations.push({ id: fId, parent_id: bId, location_type: 'floor', name: `Floor ${f}`, is_active: true });
      waterPoints.push({
        id: wpId++,
        name: `Block ${b} - Floor ${f}`,
        location: `Block ${b}, Floor ${f}`,
        building: `Block ${b}`,
        type: 'dispenser',
        campus_location_id: fId,
        is_active: true,
      });
    }
  }

  // Indoor area nested under Block 2 -> Floor 1
  const areaId = locId++;
  campusLocations.push({ id: areaId, parent_id: block2Floor1Id, location_type: 'indoor_area', name: 'East Corridor', is_active: true });
  const areaWpId = wpId++;
  waterPoints.push({
    id: areaWpId,
    name: 'Block 2 East Corridor Cooler',
    location: 'East Corridor',
    building: 'Block 2',
    type: 'water_cooler',
    campus_location_id: areaId,
    is_active: true,
  });

  // Standalone facility (no floor)
  const canteenId = locId;
  campusLocations.push({ id: canteenId, parent_id: null, location_type: 'facility', name: 'Canteen', is_active: true });
  waterPoints.push({
    id: wpId,
    name: 'Canteen',
    location: 'Canteen',
    building: 'Canteen',
    type: 'dispenser',
    campus_location_id: canteenId,
    is_active: true,
  });

  // 1. Without a block selected, floor options contain ONLY 2 unique entries: Floor 1 and Floor 2
  const allFloorOptions = getFloorFilterOptions(campusLocations, 'ALL');
  assert.deepEqual(
    allFloorOptions.map((o) => o.label),
    ['Floor 1', 'Floor 2']
  );
  assert.equal(allFloorOptions[0].locationIds.length, 6);
  assert.equal(allFloorOptions[1].locationIds.length, 6);

  // 2. Selecting Floor 1 with no block selected returns Floor 1 water points across ALL 6 blocks (plus its nested area)
  const floor1AcrossBlocks = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedFloorId: 'floor 1',
  });
  assert.equal(floor1AcrossBlocks.length, 7); // 6 blocks Floor 1 + Block 2 Floor 1 East Corridor
  assert.equal(floor1AcrossBlocks.some((wp) => wp.name === 'Canteen'), false);
  assert.equal(floor1AcrossBlocks.some((wp) => wp.name.includes('Floor 2')), false);

  // 3. When a specific block is selected, floor options contain ONLY that block's floors
  const block2FloorOptions = getFloorFilterOptions(campusLocations, String(blockIds[2]));
  assert.deepEqual(
    block2FloorOptions.map((o) => o.label),
    ['Floor 1', 'Floor 2']
  );
  assert.deepEqual(block2FloorOptions[0].locationIds, [block2Floor1Id]);

  // Filtering by Block 2 + Floor 1 shows ONLY Block 2 Floor 1 stations (including nested area)
  const block2Floor1 = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedBlockId: String(blockIds[2]),
    selectedFloorId: 'floor 1',
  });
  assert.deepEqual(
    block2Floor1.map((wp) => wp.name),
    ['Block 2 - Floor 1', 'Block 2 East Corridor Cooler']
  );

  // 4. Combining Block + Floor + Area narrows to the exact area station
  const block2Floor1Area = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedBlockId: String(blockIds[2]),
    selectedFloorId: 'floor 1',
    selectedAreaId: String(areaId),
  });
  assert.deepEqual(block2Floor1Area.map((wp) => wp.id), [areaWpId]);

  // Combining Floor + Category + Search preserves existing filter behavior
  const floor1Cooler = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedFloorId: 'floor 1',
    selectedType: 'water_cooler',
    searchQuery: 'corridor',
  });
  assert.deepEqual(floor1Cooler.map((wp) => wp.id), [areaWpId]);

  // 5. Clearing all filters restores the full directory (14 active stations)
  const cleared = filterWaterPointsStructured({
    waterPoints,
    campusLocations,
    selectedBlockId: 'ALL',
    selectedFloorId: 'ALL',
    selectedAreaId: 'ALL',
    selectedType: 'ALL',
    searchQuery: '',
  });
  assert.equal(cleared.length, waterPoints.length);
});
