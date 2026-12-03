const heroImageModules = import.meta.glob('../../assets/campus-hero.jpg', {
  eager: true,
  import: 'default',
});
const campusHeroUrl = Object.values(heroImageModules)[0] || null;

/**
 * Institutional Dashboard Hero Banner
 * Uses campus-hero.jpg with directional navy gradient overlay when present,
 * or falls back cleanly to the institutional navy gradient when absent.
 */
export function HeroBanner() {
  return (
    <section
      aria-label="Campus Hydration Banner"
      className="relative w-full h-[140px] sm:h-[156px] rounded-[13px] overflow-hidden wh-hero-gradient shadow-[0_4px_14px_rgba(20,45,85,0.10)] flex items-center"
    >
      {campusHeroUrl && (
        <>
          <img
            src={campusHeroUrl}
            alt=""
            loading="eager"
            className="absolute inset-0 w-full h-full object-cover object-center"
          />
          <div
            aria-hidden="true"
            className="absolute inset-0"
            style={{
              background:
                'linear-gradient(90deg, rgba(12,34,67,0.92) 0%, rgba(12,34,67,0.65) 45%, rgba(12,34,67,0.10) 100%)',
            }}
          />
        </>
      )}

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
