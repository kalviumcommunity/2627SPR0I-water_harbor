import { Link } from 'react-router-dom';
import { GlassWater, ArrowRight } from 'lucide-react';

/**
 * Dashboard Action Card — Report an Issue
 * Links directly to the existing /report route.
 */
export function ReportIssueCard() {
  return (
    <div className="wh-card min-h-[74px] px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div className="flex items-center gap-3 min-w-0">
        <div
          aria-hidden="true"
          className="w-[42px] h-[42px] rounded-full bg-[#EAF1FA] border border-[rgba(40,85,138,0.14)] flex items-center justify-center shrink-0"
        >
          <GlassWater className="w-5 h-5 text-[#28558A]" strokeWidth={2} />
        </div>

        <div className="min-w-0">
          <h3 className="text-[13px] sm:text-[14px] font-bold font-heading text-[#142D55] leading-snug">
            Found an empty or damaged water point?
          </h3>
          <p className="text-[11px] text-[#526075] leading-snug mt-0.5">
            Help keep the campus hydrated for everyone.
          </p>
        </div>
      </div>

      <Link
        to="/report"
        className="wh-btn-gold min-h-[40px] md:min-h-[34px] px-3.5 py-2 text-[11px] font-semibold rounded-[6px] inline-flex items-center justify-center gap-1.5 shrink-0 self-start sm:self-center"
      >
        <span>Report an Issue</span>
        <ArrowRight className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      </Link>
    </div>
  );
}

export default ReportIssueCard;
