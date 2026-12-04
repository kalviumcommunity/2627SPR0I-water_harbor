import { Building2 } from 'lucide-react';
import BlockCard from './BlockCard';

/**
 * "Water Points by Block" Overview Section
 * Displays computed block summary cards in a 1 / 2 / 3-column responsive grid.
 * Hides cleanly when no blocks exist in campusLocations.
 */
export function BlockSection({
  summary,
  loading = false,
  selectedBlockId = 'ALL',
  onSelectBlock,
}) {
  if (loading) {
    return (
      <section
        aria-label="Water Points by Block"
        className="rounded-[12px] bg-white/90 border border-[rgba(190,175,135,0.22)] p-3.5 sm:p-4 shadow-[0_2px_8px_rgba(25,45,75,0.03)] space-y-3"
      >
        <div className="flex items-center justify-between gap-2">
          <div className="h-5 w-44 bg-[#EAF1FA] rounded animate-pulse" />
          <div className="h-4 w-40 bg-[#EAF1FA] rounded animate-pulse" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 desk:grid-cols-3 gap-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="rounded-[10px] border border-[rgba(190,175,135,0.18)] bg-white p-3.5 space-y-3 animate-pulse"
            >
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-[8px] bg-[#F5F0E4]" />
                <div className="space-y-1.5 flex-1">
                  <div className="h-3.5 w-28 bg-[#EAF1FA] rounded" />
                  <div className="h-2.5 w-20 bg-[#F1F5F9] rounded" />
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div className="h-10 rounded-[7px] bg-[#E8F5EC]/60" />
                <div className="h-10 rounded-[7px] bg-[#FDF5E1]/60" />
                <div className="h-10 rounded-[7px] bg-[#FBEDEB]/60" />
              </div>
            </div>
          ))}
        </div>
      </section>
    );
  }

  const blocks = summary?.blocks || [];
  const unassigned = summary?.unassigned || null;
  const totals = summary?.totals || { blocks: 0, waterPoints: 0 };

  if (blocks.length === 0) {
    return null;
  }

  const cards = unassigned ? [...blocks, unassigned] : blocks;

  return (
    <section
      aria-label="Water Points by Block"
      className="rounded-[12px] bg-white/90 border border-[rgba(190,175,135,0.22)] p-3.5 sm:p-4 shadow-[0_2px_8px_rgba(25,45,75,0.03)] space-y-3"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5">
        <div className="flex items-center gap-2">
          <Building2
            aria-hidden="true"
            className="w-[18px] h-[18px] text-[#142D55] shrink-0"
            strokeWidth={2.1}
          />
          <h2 className="text-[15px] sm:text-[16px] font-bold font-heading text-[#142D55] tracking-tight">
            Water Points by Block
          </h2>
        </div>

        <div className="text-[11px] sm:text-[12px] font-medium text-[#526075] tabular-nums">
          Total:{' '}
          <strong className="font-semibold text-[#142D55]">{totals.blocks} Blocks</strong>
          <span className="mx-2 text-[#CBD5E1]" aria-hidden="true">
            |
          </span>
          <strong className="font-semibold text-[#142D55]">
            {totals.waterPoints} Water Points
          </strong>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 desk:grid-cols-3 gap-3">
        {cards.map((card) => (
          <BlockCard
            key={card.id}
            block={card}
            selected={
              card.id === 'other'
                ? selectedBlockId === 'OTHER'
                : String(selectedBlockId) === String(card.id)
            }
            onSelect={onSelectBlock}
          />
        ))}
      </div>
    </section>
  );
}

export default BlockSection;
