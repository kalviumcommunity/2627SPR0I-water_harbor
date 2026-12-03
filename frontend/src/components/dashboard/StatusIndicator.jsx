import { Check, TriangleAlert, Wrench } from 'lucide-react';

const INDICATOR_STYLES = {
  resolved: {
    boxClass: 'bg-[#E8F5EC]/80 border border-[#C5E6CF]/75',
    iconClass: 'text-[#25834C]',
    Icon: Check,
  },
  noReport: {
    boxClass: 'bg-[#FDF5E1]/85 border border-[#F3DFAD]/80',
    iconClass: 'text-[#B88414]',
    Icon: TriangleAlert,
  },
  reported: {
    boxClass: 'bg-[#FBEDEB]/85 border border-[#F2CBC6]/80',
    iconClass: 'text-[#C9574E]',
    Icon: Wrench,
  },
};

/**
 * Compact tinted status sub-indicator inside each BlockCard.
 * Stacks cleanly below 380px so labels never truncate at 320px width.
 */
export function StatusIndicator({ type = 'resolved', count = 0, label }) {
  const style = INDICATOR_STYLES[type] || INDICATOR_STYLES.resolved;
  const Icon = style.Icon;

  return (
    <div
      className={`rounded-[7px] px-2 py-1.5 flex flex-col min-[380px]:flex-row min-[380px]:items-center gap-0.5 min-[380px]:gap-1.5 min-w-0 ${style.boxClass}`}
    >
      <div className="flex items-center gap-1 min-[380px]:contents">
        <Icon
          aria-hidden="true"
          className={`w-3.5 h-3.5 shrink-0 ${style.iconClass}`}
          strokeWidth={2.3}
        />
        <span className="text-[12px] font-bold text-[#142D55] tabular-nums leading-tight min-[380px]:hidden">
          {count}
        </span>
      </div>
      <div className="min-w-0 leading-tight text-left">
        <div className="hidden min-[380px]:block text-[12px] font-bold text-[#142D55] tabular-nums leading-tight">
          {count}
        </div>
        <div className="text-[10px] font-medium text-[#4A5668] leading-tight truncate">
          {label}
        </div>
      </div>
    </div>
  );
}

export default StatusIndicator;
