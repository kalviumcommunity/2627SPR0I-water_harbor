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
        className="absolute inset-0 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: "url('/campus-hero-bg.jpg')" }}
      />
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(105deg, rgba(12, 34, 67, 0.90) 0%, rgba(16, 42, 82, 0.78) 52%, rgba(20, 45, 85, 0.66) 100%)',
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
