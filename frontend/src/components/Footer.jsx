import { Link } from 'react-router-dom';
import { Droplet } from 'lucide-react';
import { BRAND } from '../utils/constants';

/**
 * Institutional Minimal Footer
 * Ivory surface with warm-gold accent line and deep-navy typography.
 */
export function Footer() {
  return (
    <footer className="mt-14 border-t-2 border-[rgba(196,164,92,0.40)] bg-[#FFFDF8] py-7 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4 text-xs">
        {/* Brand Identity */}
        <div className="flex items-center gap-2.5 flex-wrap justify-center md:justify-start">
          <div
            aria-hidden="true"
            className="w-6 h-6 rounded-[6px] bg-[#142D55] flex items-center justify-center text-white shrink-0"
          >
            <Droplet className="w-3.5 h-3.5 text-[#D0B46F] fill-[#D0B46F]/25" />
          </div>
          <span className="font-heading font-bold text-[#142D55]">
            {BRAND.product}
          </span>
          <span className="text-[#9A7B38]" aria-hidden="true">
            &bull;
          </span>
          <span className="text-[#526075] font-medium">{BRAND.tagline}</span>
        </div>

        {/* Footer Navigation */}
        <nav
          aria-label="Footer Navigation"
          className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1 text-[#526075] font-medium"
        >
          <Link
            to="/"
            className="min-h-[40px] md:min-h-0 inline-flex items-center hover:text-[#142D55] transition-colors"
          >
            Water Points Directory
          </Link>
          <Link
            to="/report"
            className="min-h-[40px] md:min-h-0 inline-flex items-center hover:text-[#142D55] transition-colors"
          >
            Report an Issue
          </Link>
          <Link
            to="/staff"
            className="min-h-[40px] md:min-h-0 inline-flex items-center hover:text-[#142D55] transition-colors"
          >
            Facilities Portal
          </Link>
        </nav>

        {/* Product Truth Notice */}
        <div className="text-center md:text-right text-[11px] text-[#526075]">
          Human-reported by campus students &bull; Verified by facilities staff
        </div>
      </div>
    </footer>
  );
}

export default Footer;
