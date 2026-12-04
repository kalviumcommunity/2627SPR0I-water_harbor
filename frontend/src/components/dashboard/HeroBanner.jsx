/**
 * Institutional Dashboard Hero Banner
 * Panoramic dark navy campus banner blending smoothly into the un-tinted
 * CHRIST University campus photograph on the centre-right, accented with
 * serif display typography and a restrained curved gold border line.
 */
export function HeroBanner() {
  return (
    <section
      aria-label="Campus Hydration Banner"
      className="relative w-full h-[188px] sm:h-[224px] lg:h-[252px] rounded-[14px] overflow-hidden bg-[#0C2243] shadow-[0_6px_20px_rgba(12,34,67,0.14)] flex items-start"
    >
      {/* Campus Photograph Layer (centre-right prominent, natural proportions) */}
      <div
        aria-hidden="true"
        className="absolute inset-y-0 right-0 w-full sm:w-[80%] lg:w-[68%] bg-cover bg-no-repeat"
        style={{
          backgroundImage: "url('/campus-hero-bg.jpg')",
          backgroundPosition: 'center 24%',
          WebkitMaskImage:
            'linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.85) 18%, black 34%, black 100%)',
          maskImage:
            'linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.85) 18%, black 34%, black 100%)',
        }}
      />

      {/* Smooth Left-to-Right Navy Overlay (completely transparent over centre & right) */}
      <div
        aria-hidden="true"
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(90deg, rgba(12, 34, 67, 0.98) 0%, rgba(12, 34, 67, 0.92) 26%, rgba(12, 34, 67, 0.62) 40%, rgba(12, 34, 67, 0.14) 54%, rgba(12, 34, 67, 0) 66%)',
        }}
      />

      {/* Subtle Curved Gold Decorative Accent on Far-Right Edge */}
      <svg
        aria-hidden="true"
        viewBox="0 0 120 260"
        fill="none"
        preserveAspectRatio="none"
        className="pointer-events-none absolute inset-y-0 right-0 h-full w-[72px] sm:w-[96px] z-10"
      >
        <path
          d="M116 -10 C 48 64, 48 196, 116 270"
          stroke="#D0B46F"
          strokeWidth="1.75"
          strokeOpacity="0.65"
        />
      </svg>

      {/* Upper-Left Serif Display Heading */}
      <div className="relative z-10 px-6 sm:px-9 lg:px-11 pt-7 sm:pt-9 lg:pt-11 max-w-[380px] sm:max-w-[440px]">
        <h1
          style={{ fontFamily: '"Playfair Display", Georgia, "Times New Roman", serif' }}
          className="text-[26px] sm:text-[34px] lg:text-[40px] font-bold text-white leading-[1.12] tracking-tight drop-shadow-[0_1px_2px_rgba(12,34,67,0.35)]"
        >
          Stay Hydrated,
          <br />
          Stay on <span className="text-[#D0B46F]">Campus</span>
        </h1>
        <div
          aria-hidden="true"
          className="mt-3 h-[3px] w-10 rounded-full bg-[#C4A45C]"
        />
      </div>
    </section>
  );
}

export default HeroBanner;
