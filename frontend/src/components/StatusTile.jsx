import { Droplet, Check, TriangleAlert, Wrench } from 'lucide-react';

const TILE_VARIANTS = {
  all: {
    circleClass: 'bg-[#EAF1FA] border border-[rgba(40,85,138,0.14)]',
    iconClass: 'text-[#28558A]',
    Icon: Droplet,
  },
  resolved: {
    circleClass: 'bg-[#E8F5EC] border border-[#C5E6CF]',
    iconClass: 'text-[#25834C]',
    Icon: Check,
  },
  none: {
    circleClass: 'bg-[#FDF5E1] border border-[#F3DFAD]',
    iconClass: 'text-[#B88414]',
    Icon: TriangleAlert,
  },
  reported: {
    circleClass: 'bg-[#FBEDEB] border border-[#F2CBC6]',
    iconClass: 'text-[#C9574E]',
    Icon: Wrench,
  },
};

/**
 * Horizontal Institutional Overview Stat Card
 * Preserves filter-on-click and aria-pressed semantics while matching
 * the dashboard reference card layout (icon circle on left, label + count on right).
 */
export function StatusTile({
  label,
  count,
  type = 'all', // 'all' | 'resolved' | 'none' | 'reported'
  description,
  active,
  onClick,
  id,
}) {
  const variant = TILE_VARIANTS[type] || TILE_VARIANTS.all;
  const Icon = variant.Icon;

  return (
    <button
      type="button"
      id={id}
      onClick={onClick}
      aria-pressed={active}
      title={description || undefined}
      className={`wh-card group relative w-full min-h-[76px] px-3 sm:px-4 py-2.5 sm:py-3 flex items-center gap-2.5 sm:gap-3.5 text-left cursor-pointer ${
        active ? '!border-[1.5px] !border-[#142D55] bg-[#FFFDF8]' : ''
      }`}
    >
      <div
        aria-hidden="true"
        className={`w-9 h-9 sm:w-[42px] sm:h-[42px] rounded-full shrink-0 flex items-center justify-center ${variant.circleClass}`}
      >
        <Icon className={`w-4 h-4 sm:w-5 sm:h-5 ${variant.iconClass}`} strokeWidth={2.2} />
      </div>

      <div className="flex-1 min-w-0">
        <div className="text-[10px] sm:text-[12px] font-medium text-[#526075] leading-tight">
          {label}
        </div>
        <div className="flex items-baseline justify-between gap-1.5 mt-0.5">
          <span className="text-[20px] sm:text-[24px] font-bold tracking-tight text-[#142D55] leading-tight tabular-nums font-heading">
            {count}
          </span>
          {active && (
            <span className="text-[10px] font-semibold text-[#142D55] bg-[#EAF1FA] border border-[rgba(20,45,85,0.12)] px-1.5 py-0.5 rounded shrink-0">
              Filtered
            </span>
          )}
        </div>
      </div>
    </button>
  );
}

export default StatusTile;
