/**
 * Institutional Dashboard Hero Banner
 * Renders the local campus background visual behind a dominant dark navy
 * translucent overlay to preserve text contrast and institutional branding.
 */
export function HeroBanner() {
  return (
    <section
      aria-label="Campus Hydration Banner"
      className="relative w-full h-[132px] sm:h-[146px] rounded-[13px] overflow-hidden wh-hero-gradient shadow-[0_4px_14px_rgba(20,45,85,0.10)] flex items-center"
    >
      <div
        aria-hidden="true"
        className="absolute inset-y-0 right-0 w-[320px] sm:w-[390px] lg:w-[430px] bg-no-repeat"
        style={{
          backgroundImage: "url('/campus-hero-bg.jpg')",
          backgroundSize: '100% auto',
          backgroundPosition: 'right 26%',
          WebkitMaskImage:
            'linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.55) 28%, black 58%, black 100%)',
          maskImage:
            'linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.55) 28%, black 58%, black 100%)',
        }}
      />
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(95deg, rgba(12, 34, 67, 0.94) 0%, rgba(12, 34, 67, 0.78) 46%, rgba(16, 42, 82, 0.42) 76%, rgba(20, 45, 85, 0.34) 100%)',
        }}
      />

      <div className="relative z-10 px-6 sm:px-[30px] max-w-[340px]">
        <h1 className="font-heading text-[22px] sm:text-[28px] font-bold text-white leading-[1.15] tracking-tight">
          Stay Hydrated,
          <br />
          Stay on <span className="text-[#D0B46F]">Campus</span>
        </h1>
        <div
          aria-hidden="true"
          className="mt-2.5 h-[3px] w-8 rounded-full bg-[#C4A45C]"
        />
      </div>
    </section>
  );
}

export default HeroBanner;
