import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import WhatsAppReportCard from '../../src/components/dashboard/WhatsAppReportCard';
import { getWhatsAppConfig } from '../../src/lib/whatsapp';

describe('WhatsAppReportCard', () => {
  it('renders scannable QR SVG and direct WhatsApp link when configured', () => {
    const config = getWhatsAppConfig({
      VITE_WHATSAPP_REPORT_NUMBER: '+91 98765 43210',
    });

    const { container } = render(
      <MemoryRouter>
        <WhatsAppReportCard config={config} />
      </MemoryRouter>
    );

    const directLink = screen.getByTestId('whatsapp-direct-link');
    expect(directLink.getAttribute('href')).toBe(
      'https://wa.me/919876543210?text=Block%201%20Floor%201%20-%20No%20water'
    );

    const qrContainer = screen.getByTestId('whatsapp-qr-container');
    expect(qrContainer).toBeTruthy();
    const svg = qrContainer.querySelector('svg');
    expect(svg).toBeTruthy();
    expect(container.textContent).toContain('Block 1 Floor 1 - No water');
  });

  it('renders nothing without developer warnings when WhatsApp is unconfigured', () => {
    const config = getWhatsAppConfig({});

    const { container } = render(
      <MemoryRouter>
        <WhatsAppReportCard config={config} />
      </MemoryRouter>
    );

    expect(container.firstChild).toBeNull();
    expect(container.textContent).not.toContain('VITE_WHATSAPP_REPORT_NUMBER');
    expect(screen.queryByTestId('whatsapp-unconfigured-fallback')).toBeNull();
    expect(screen.queryByTestId('whatsapp-qr-container')).toBeNull();
    expect(screen.queryByTestId('whatsapp-direct-link')).toBeNull();
  });
});
