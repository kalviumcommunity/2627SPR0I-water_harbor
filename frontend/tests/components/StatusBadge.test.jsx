import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import React from 'react';
import StatusBadge from '../../src/components/common/StatusBadge';
import { REPORT_STATUS, DISPLAY_STATUS } from '../../src/utils/constants';

describe('StatusBadge component (BL-4.7b)', () => {
  it('renders reported unavailable status correctly', () => {
    render(<StatusBadge status={REPORT_STATUS.REPORTED_UNAVAILABLE} />);
    const badge = screen.getByRole('status');
    expect(badge).toBeDefined();
    expect(badge.textContent).toContain(DISPLAY_STATUS.UNAVAILABLE);
    expect(badge.className).toContain('badge-unavailable');
  });

  it('renders staff confirmed resolved status correctly', () => {
    render(<StatusBadge status={REPORT_STATUS.STAFF_CONFIRMED_RESOLVED} />);
    const badge = screen.getByRole('status');
    expect(badge).toBeDefined();
    expect(badge.textContent).toContain(DISPLAY_STATUS.RESOLVED);
    expect(badge.className).toContain('badge-resolved');
  });

  it('renders unknown / default status for unrecognized status', () => {
    render(<StatusBadge status="other_status" />);
    const badge = screen.getByRole('status');
    expect(badge).toBeDefined();
    expect(badge.textContent).toContain(DISPLAY_STATUS.UNKNOWN);
    expect(badge.className).toContain('badge-unknown');
  });
});
