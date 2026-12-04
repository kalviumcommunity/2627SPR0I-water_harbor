import { useState } from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Clock, Wrench, ThumbsUp, Check, Camera, MessageCircle } from 'lucide-react';
import { formatRelativeTime, getReportAgeingTier } from '../utils/formatTime';
import { formatWaterPointType, formatLocationPath } from '../lib/locationFilters';

function getCardStatusMeta(serverStatus, activeReport, recentResolvedReport) {
  if (serverStatus === 'reported_unavailable' || activeReport) {
    return {
      computedStatus: 'reported_unavailable',
      statusLabel: 'Reported unavailable',
      badgeStyle: 'bg-[#FBEDEB] text-[#991B1B] border-[#F2CBC6]',
      dotColor: 'bg-[#C9574E]',
    };
  }
  if (serverStatus === 'staff_confirmed_resolved' || recentResolvedReport) {
    return {
      computedStatus: 'staff_confirmed_resolved',
      statusLabel: 'Staff-confirmed resolved',
      badgeStyle: 'bg-[#E8F5EC] text-[#1E6B3E] border-[#C5E6CF]',
      dotColor: 'bg-[#25834C]',
    };
  }
  return {
    computedStatus: 'no_recent_report',
    statusLabel: 'Unknown / No Recent Report',
    badgeStyle: 'bg-[#F8FAFC] text-[#475569] border-[#DFE6F0]',
    dotColor: 'bg-[#8C9CB3]',
  };
}

/**
 * Institutional WaterPointCard Component
 * Restyled surface and palette using the CHRIST University dashboard tokens
 * while preserving all status logic, test hooks, and confirmation actions.
 */
export function WaterPointCard({
  waterPoint,
  activeReport,
  recentResolvedReport,
  isConfirmed = false,
  onConfirmReport,
}) {
  const [confirming, setConfirming] = useState(false);

  const serverStatus = waterPoint?.current_status;
  const { computedStatus, statusLabel, badgeStyle, dotColor } = getCardStatusMeta(
    serverStatus,
    activeReport,
    recentResolvedReport
  );

  const locationPathLabel = formatLocationPath(waterPoint);
  const typeLabel = formatWaterPointType(waterPoint.type);

  const handleConfirmClick = async () => {
    if (!activeReport || !onConfirmReport || isConfirmed || confirming) return;
    setConfirming(true);
    try {
      await onConfirmReport(activeReport.id);
    } finally {
      setConfirming(false);
    }
  };

  return (
    <article
      data-testid="water-point-card"
      data-status={computedStatus}
      className="wh-wp-card water-point-card p-4 sm:p-5 flex flex-col justify-between group"
    >
      <div>
        {/* Header: Facility/Type Pills + Status Dot Badge */}
        <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="inline-block px-2 py-0.5 text-[11px] font-medium text-[#526075] bg-[#F5F0E4]/75 border border-[rgba(196,164,92,0.30)] rounded-[5px]">
              {waterPoint.location_path?.[0]?.name || waterPoint.building || 'Campus Facility'}
            </span>
            {typeLabel && (
              <span className="inline-block px-2 py-0.5 text-[11px] font-medium text-[#142D55] bg-[#EAF1FA] border border-[rgba(40,85,138,0.14)] rounded-[5px]">
                {typeLabel}
              </span>
            )}
          </div>

          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[11px] font-semibold rounded-full border ${badgeStyle}`}
          >
            <span className={`w-1.5 h-1.5 rounded-full ${dotColor} shrink-0`} />
            <span>{statusLabel}</span>
          </span>
        </div>

        {/* Station Name */}
        <h3 className="text-[15px] font-bold font-heading text-[#142D55] leading-snug tracking-tight mb-1 group-hover:text-[#193C70] transition-colors">
          {waterPoint.name}
        </h3>

        {/* Location string */}
        <div className="flex items-center gap-1.5 text-xs text-[#526075] mb-1.5">
          <MapPin className="w-3.5 h-3.5 shrink-0 text-[#68758A]" aria-hidden="true" />
          <span className="truncate">{waterPoint.location}</span>
        </div>

        {locationPathLabel && locationPathLabel !== waterPoint.building && (
          <p className="text-[11px] text-[#68758A] mb-3 truncate" title={locationPathLabel}>
            {locationPathLabel}
          </p>
        )}

        {/* Status Callout Box */}
        {computedStatus === 'reported_unavailable' &&
          activeReport &&
          (() => {
            const ageingTier = getReportAgeingTier(activeReport.reported_at);
            return (
              <div className="bg-[#FBEDEB]/70 border border-[#F2CBC6] rounded-[8px] p-3 mb-3.5 text-xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="font-semibold text-[#991B1B] text-[11px] uppercase tracking-wider">
                      Reported Issue
                    </span>
                    {activeReport.source === 'whatsapp' && (
                      <span
                        data-testid="whatsapp-source-badge"
                        className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-semibold bg-[#E8F5EC] text-[#1E6B3E] border border-[#C5E6CF]"
                      >
                        <MessageCircle className="w-2.5 h-2.5" aria-hidden="true" />
                        <span>via WhatsApp</span>
                      </span>
                    )}
                    {ageingTier && (
                      <span
                        className={`inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold border ${ageingTier.bgClass}`}
                      >
                        {ageingTier.label}
                      </span>
                    )}
                  </div>
                  {activeReport.confirmation_count > 0 && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-white text-[#991B1B] border border-[#F2CBC6]">
                      {activeReport.confirmations_capped ||
                      activeReport.confirmation_count >= 5
                        ? '5+ noticed'
                        : `${activeReport.confirmation_count} noticed`}
                    </span>
                  )}
                </div>
                <p className="text-[#142D55] italic leading-relaxed">
                  &ldquo;{activeReport.description}&rdquo;
                </p>
                {activeReport.public_note && (
                  <div className="bg-[#EAF1FA] border border-[rgba(40,85,138,0.20)] rounded-[6px] p-2 text-[11px] text-[#142D55]">
                    <span className="font-semibold block text-[10px] uppercase tracking-wider text-[#193C70] mb-0.5">
                      Facilities Advisory
                    </span>
                    <span>{activeReport.public_note}</span>
                  </div>
                )}
                {activeReport.has_photo && (
                  <div className="inline-flex items-center gap-1.5 px-2 py-1 rounded-[5px] bg-white border border-[#F2CBC6] text-[10px] font-medium text-[#526075]">
                    <Camera className="w-3 h-3 text-[#C9574E]" aria-hidden="true" />
                    <span>Photo attached for facilities staff review</span>
                  </div>
                )}
                <div className="flex items-center justify-between gap-2 pt-0.5">
                  <div className="flex items-center gap-1 text-[11px] text-[#526075]">
                    <Clock className="w-3 h-3" aria-hidden="true" />
                    <span>Reported {formatRelativeTime(activeReport.reported_at)}</span>
                  </div>
                  {onConfirmReport && (
                    <button
                      type="button"
                      onClick={handleConfirmClick}
                      disabled={isConfirmed || confirming}
                      className={`min-h-[40px] md:min-h-[28px] inline-flex items-center gap-1 px-2.5 py-1 rounded-[6px] text-[11px] font-semibold border transition-colors ${
                        isConfirmed
                          ? 'bg-[#E8F5EC] text-[#1E6B3E] border-[#C5E6CF] cursor-default'
                          : 'bg-white text-[#142D55] border-[rgba(190,175,135,0.45)] hover:bg-[#EAF1FA] cursor-pointer'
                      } disabled:opacity-75`}
                    >
                      {isConfirmed ? (
                        <>
                          <Check className="w-3 h-3" aria-hidden="true" />
                          <span>Confirmed</span>
                        </>
                      ) : (
                        <>
                          <ThumbsUp className="w-3 h-3" aria-hidden="true" />
                          <span>{confirming ? 'Saving...' : "I've noticed this too"}</span>
                        </>
                      )}
                    </button>
                  )}
                </div>
              </div>
            );
          })()}

        {computedStatus === 'staff_confirmed_resolved' && recentResolvedReport && (
          <div className="bg-[#E8F5EC]/70 border border-[#C5E6CF] rounded-[8px] p-3 mb-3.5 text-xs space-y-1">
            <span className="font-semibold text-[#1E6B3E] block text-[11px] uppercase tracking-wider">
              Repaired &bull; {recentResolvedReport.resolved_by || 'Staff'}
            </span>
            {recentResolvedReport.resolution_notes && (
              <p className="text-[#142D55] leading-relaxed">
                {recentResolvedReport.resolution_notes}
              </p>
            )}
            <div className="flex items-center gap-1 text-[11px] text-[#526075] pt-0.5">
              <Clock className="w-3 h-3" aria-hidden="true" />
              <span>Resolved {formatRelativeTime(recentResolvedReport.resolved_at)}</span>
            </div>
          </div>
        )}

        {(computedStatus === 'no_recent_report' || computedStatus === 'operational') && (
          <div className="bg-[#F8F9FC] border border-[#EDF1F7] rounded-[8px] p-2.5 mb-3.5 text-[11px] text-[#526075] flex items-center gap-1.5">
            <Clock className="w-3 h-3 text-[#68758A] shrink-0" aria-hidden="true" />
            <span>No recent report submitted. Status is not sensor-verified.</span>
          </div>
        )}
      </div>

      {/* Action Row */}
      <div className="pt-3 border-t border-[#EDF1F7] flex items-center justify-between gap-3 text-xs">
        <span className="text-[11px] font-mono text-[#68758A] tabular-nums">
          ID #{waterPoint.id}
        </span>

        <Link
          to={`/report?wp=${waterPoint.id}`}
          className="wh-btn-secondary min-h-[40px] md:min-h-[32px] inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
        >
          <Wrench className="w-3 h-3 text-[#9A7B38]" aria-hidden="true" />
          <span>Report Issue</span>
        </Link>
      </div>
    </article>
  );
}

export default WaterPointCard;
