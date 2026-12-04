import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { IssueReportModal } from '../../src/components/reports/IssueReportModal';

describe('ReportForm / IssueReportModal component (BL-4.7b)', () => {
  const dummyWaterPoint = {
    id: 42,
    name: 'Science Block Fountain 1',
    description: 'Ground floor dispenser',
  };

  it('renders modal with water point name and inputs', () => {
    render(
      <IssueReportModal
        isOpen={true}
        waterPoint={dummyWaterPoint}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
      />
    );

    expect(screen.getByText(/Science Block Fountain 1/i)).toBeDefined();
    expect(screen.getByLabelText(/describe the issue/i)).toBeDefined();
  });

  it('locks submit button and prevents double submissions during submit', async () => {
    let resolveSubmit;
    const pendingPromise = new Promise((resolve) => {
      resolveSubmit = resolve;
    });
    const onSubmit = vi.fn().mockReturnValue(pendingPromise);

    render(
      <IssueReportModal
        isOpen={true}
        waterPoint={dummyWaterPoint}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />
    );

    const textarea = screen.getByLabelText(/describe the issue/i);
    // Initially disabled because description is empty
    const submitBtn = screen.getByRole('button', { name: /submit report/i });
    expect(submitBtn.disabled).toBe(true);

    // Enter valid description
    fireEvent.change(textarea, { target: { value: 'Water filter warning light is blinking red' } });
    expect(submitBtn.disabled).toBe(false);

    // Fire submit
    fireEvent.click(submitBtn);

    // Verify submit button is disabled immediately to prevent duplicate requests
    await waitFor(() => {
      expect(submitBtn.disabled).toBe(true);
      expect(submitBtn.textContent).toContain('Submitting');
    });

    expect(onSubmit).toHaveBeenCalledTimes(1);

    // Complete the submission
    await act(async () => {
      resolveSubmit({ success: true });
      await pendingPromise;
    });
  });

  it('validates description max length before calling onSubmit', () => {
    const onSubmit = vi.fn();
    render(
      <IssueReportModal
        isOpen={true}
        waterPoint={dummyWaterPoint}
        onClose={vi.fn()}
        onSubmit={onSubmit}
      />
    );

    const textarea = screen.getByLabelText(/describe the issue/i);
    const longText = 'a'.repeat(505);
    fireEvent.change(textarea, { target: { value: longText } });

    const submitBtn = screen.getByRole('button', { name: /submit report/i });
    fireEvent.click(submitBtn);

    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText(/cannot exceed 500 characters/i)).toBeDefined();
  });
});
