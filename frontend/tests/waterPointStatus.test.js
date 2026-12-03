import test from 'node:test';
import assert from 'node:assert/strict';

import { getCardStatusMeta } from '../src/utils/waterPointStatus.js';

test('reported water points use red status metadata', () => {
  const meta = getCardStatusMeta('reported_unavailable', null, null);
  assert.equal(meta.computedStatus, 'reported_unavailable');
  assert.match(meta.badgeStyle, /FBEDEB/);
});

test('resolved water points use green status metadata', () => {
  const meta = getCardStatusMeta('staff_confirmed_resolved', null, { id: 1 });
  assert.equal(meta.computedStatus, 'staff_confirmed_resolved');
  assert.match(meta.badgeStyle, /E8F5EC/);
});

test('neither report case uses no-recent-report and never working labels', () => {
  const meta = getCardStatusMeta(null, null, null);
  assert.equal(meta.computedStatus, 'no_recent_report');
  assert.equal(meta.statusLabel, 'No recent report');
  assert.equal(meta.statusLabel.includes('Operational'), false);
  assert.equal(meta.statusLabel.includes('Working'), false);
});
