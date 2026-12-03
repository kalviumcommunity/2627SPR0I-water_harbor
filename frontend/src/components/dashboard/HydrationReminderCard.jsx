import { Droplet } from 'lucide-react';

/**
 * Dashboard Action Card — Hydration Reminder
 * Includes a subtle decorative gold botanical motif on the far right.
 */
export function HydrationReminderCard() {
  return (
    <div className="wh-card relative overflow-hidden min-h-[78px] px-4 py-3.5 flex items-center gap-3">
      <div
        aria-hidden="true"
        className="w-[42px] h-[42px] rounded-full bg-[#EAF1FA] border border-[rgba(40,85,138,0.14)] flex items-center justify-center shrink-0"
      >
        <Droplet className="w-5 h-5 text-[#142D55]" strokeWidth={2.1} />
      </div>

      <div className="relative z-10 min-w-0 pr-10">
        <h3 className="text-[13px] sm:text-[14px] font-bold font-heading text-[#142D55] leading-snug">
          Hydration Reminder
        </h3>
        <p className="text-[11px] text-[#526075] leading-snug mt-0.5">
          Drink water regularly and take care of your health on campus.
        </p>
      </div>

      {/* Decorative low-contrast botanical/water motif */}
      <svg
        aria-hidden="true"
        viewBox="0 0 64 64"
        fill="none"
        className="pointer-events-none absolute right-2.5 bottom-0 w-14 h-14 text-[#B69A5B] opacity-20"
      >
        <path
          d="M32 62C32 44 38 28 50 16"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
        <path
          d="M35 46C24 44 18 35 20 22C31 24 38 33 35 46Z"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
        <path
          d="M40 36C41 24 49 17 60 18C59 30 51 37 40 36Z"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
        <path
          d="M32 56C22 55 15 48 14 38C24 39 31 46 32 56Z"
          stroke="currentColor"
          strokeWidth="1.4"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
}

export default HydrationReminderCard;
