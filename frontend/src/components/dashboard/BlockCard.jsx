import { Building2, ChevronRight } from 'lucide-react';
import StatusIndicator from './StatusIndicator';

/**
 * Interactive Campus Block Summary Card
 * Filters the directory below to the selected block and scrolls to #discovery-section.
 */
export function BlockCard({ block, selected = false, onSelect }) {
  return (
    <button
      type="button"
      onClick={() => onSelect?.(block)}
      aria-label={`View ${block.name} water points`}
      aria-pressed={selected}
      className={`wh-card group w-full p-3 text-left cursor-pointer ${
        selected ? '!border-[1.5px] !border-[#142D55] bg-[#FFFDF8]' : ''
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <div
            aria-hidden="true"
            className="w-8 h-8 rounded-[7px] bg-[#F5F0E4] border border-[rgba(196,164,92,0.32)] flex items-center justify-center shrink-0"
          >
            <Building2 className="w-4 h-4 text-[#9A7B38]" strokeWidth={2} />
          </div>

          <div className="min-w-0">
            <div className="text-[12px] sm:text-[13px] font-bold text-[#142D55] leading-snug truncate font-heading">
              {block.name}
            </div>
            <div className="text-[10px] font-medium text-[#526075] leading-snug tabular-nums">
              {block.total} Water Points
            </div>
          </div>
        </div>

        <ChevronRight
          aria-hidden="true"
          className="w-4 h-4 text-[#68758A] group-hover:text-[#142D55] shrink-0 transition-colors"
        />
      </div>

      <div className="grid grid-cols-3 gap-1.5 mt-2.5">
        <StatusIndicator type="resolved" count={block.resolved} label="Resolved" />
        <StatusIndicator type="noReport" count={block.noReport} label="No report" />
        <StatusIndicator type="reported" count={block.reported} label="Reported" />
      </div>
    </button>
  );
}

export default BlockCard;
