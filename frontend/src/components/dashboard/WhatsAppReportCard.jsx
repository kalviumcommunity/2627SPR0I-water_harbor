import { Link } from 'react-router-dom';
import { QRCodeSVG } from 'qrcode.react';
import { MessageCircle, ExternalLink, Smartphone, AlertTriangle, ArrowRight } from 'lucide-react';
import { getWhatsAppConfig } from '../../lib/whatsapp';

/**
 * Student-facing WhatsApp Reporting Section with scannable QR code and direct
 * mobile chat link. Reads the reporting phone number from frontend environment
 * configuration (`VITE_WHATSAPP_REPORT_NUMBER`) and renders a clean fallback
 * when unconfigured.
 */
export function WhatsAppReportCard({ config: configOverride = null }) {
  const { isConfigured, prefillMessage, chatUrl } = configOverride || getWhatsAppConfig();

  return (
    <section
      aria-label="WhatsApp Issue Reporting"
      data-testid="whatsapp-report-section"
      className="wh-card p-4 sm:p-5"
    >
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-5">
        {/* Left: Institutional copy, format guidance, and mobile CTA */}
        <div className="space-y-2.5 min-w-0 flex-1">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#E8F5EC] text-[#1E6B3E] border border-[#C5E6CF]">
            <MessageCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>WhatsApp Quick Report</span>
          </div>

          <div>
            <h2 className="text-[15px] sm:text-[17px] font-bold font-heading text-[#142D55] tracking-tight">
              Report an Unavailable Water Point via WhatsApp
            </h2>
            <p className="text-xs sm:text-[13px] text-[#526075] mt-1 leading-relaxed max-w-2xl">
              {isConfigured
                ? 'Scan the QR code on desktop or tap the button on mobile to open WhatsApp with a prefilled issue message. Your report is logged directly to the Campus WaterPoint Board and facilities queue.'
                : 'WhatsApp reporting allows students to submit water point issues directly from their phone. Once configured by campus administrators, a scannable QR code and direct WhatsApp chat button will appear here.'}
            </p>
          </div>

          <div className="inline-flex flex-wrap items-center gap-1.5 px-3 py-1.5 rounded-[7px] bg-[#F8F9FC] border border-[rgba(190,175,135,0.32)] text-[11px] sm:text-xs text-[#142D55]">
            <span className="font-semibold text-[#526075]">Message format:</span>
            <code className="font-mono font-semibold text-[#142D55]">{prefillMessage}</code>
          </div>

          <div className="pt-1 flex flex-wrap items-center gap-2.5">
            {isConfigured ? (
              <>
                <a
                  href={chatUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  data-testid="whatsapp-direct-link"
                  className="min-h-[42px] md:min-h-[38px] px-4 py-2 rounded-[7px] bg-[#1E6B3E] hover:bg-[#175732] text-white text-xs sm:text-[13px] font-semibold inline-flex items-center justify-center gap-2 transition-colors shadow-xs"
                >
                  <MessageCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span>Open WhatsApp Chat</span>
                  <ExternalLink className="w-3.5 h-3.5 shrink-0 opacity-85" aria-hidden="true" />
                </a>

                <Link
                  to="/report"
                  className="wh-btn-secondary min-h-[42px] md:min-h-[38px] px-3.5 py-2 text-xs font-semibold inline-flex items-center justify-center gap-1.5"
                >
                  <span>Use Web Form Instead</span>
                  <ArrowRight className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                </Link>
              </>
            ) : (
              <Link
                to="/report"
                className="wh-btn-gold min-h-[42px] md:min-h-[38px] px-4 py-2 text-xs font-semibold rounded-[7px] inline-flex items-center justify-center gap-1.5"
              >
                <span>Report via Web Form</span>
                <ArrowRight className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
              </Link>
            )}
          </div>
        </div>

        {/* Right: Scannable QR Code or Configuration Fallback */}
        <div className="shrink-0 flex flex-col items-center justify-center">
          {isConfigured ? (
            <div
              data-testid="whatsapp-qr-container"
              className="flex flex-col items-center gap-2 p-3 rounded-[10px] bg-white border border-[rgba(190,175,135,0.34)] shadow-[0_2px_8px_rgba(20,45,85,0.05)]"
            >
              <QRCodeSVG
                value={chatUrl}
                size={152}
                level="M"
                marginSize={2}
                bgColor="#FFFFFF"
                fgColor="#142D55"
                title="Scan to open WhatsApp water point reporting chat"
                className="w-36 h-36 sm:w-40 sm:h-40 block"
              />
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-[#526075]">
                <Smartphone className="w-3.5 h-3.5 text-[#1E6B3E] shrink-0" aria-hidden="true" />
                <span>Scan with phone camera</span>
              </div>
            </div>
          ) : (
            <div
              data-testid="whatsapp-unconfigured-fallback"
              className="w-full md:w-[230px] p-3.5 rounded-[10px] bg-[#F8F9FC] border border-dashed border-[rgba(190,175,135,0.50)] text-center space-y-1.5"
            >
              <div className="w-9 h-9 rounded-full bg-[#FDF5E1] border border-[#F3DFAD] flex items-center justify-center mx-auto text-[#8A6108]">
                <AlertTriangle className="w-4 h-4" aria-hidden="true" />
              </div>
              <p className="text-xs font-semibold text-[#142D55]">
                WhatsApp Number Not Configured
              </p>
              <p className="text-[11px] text-[#526075] leading-snug">
                Set <code className="font-mono text-[#142D55]">VITE_WHATSAPP_REPORT_NUMBER</code>{' '}
                in frontend environment configuration to activate the QR code and direct chat link.
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

export default WhatsAppReportCard;
