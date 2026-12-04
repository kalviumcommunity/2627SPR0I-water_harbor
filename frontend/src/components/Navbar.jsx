import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Droplet,
  AlertCircle,
  LayoutDashboard,
  UserRound,
  LogOut,
  Menu,
  X,
} from 'lucide-react';
import { useApp } from '../context/useApp';
import { BRAND } from '../utils/constants';

const emblemModules = import.meta.glob('../assets/christ-emblem.png', {
  eager: true,
  import: 'default',
});
const christEmblemUrl = Object.values(emblemModules)[0] || null;

/**
 * Institutional Global Header (CHRIST University — Water Harbour)
 * Matches the dashboard reference header while preserving error banner,
 * authenticated staff session controls, and full mobile navigation drawer.
 */
export function Navbar() {
  const location = useLocation();
  const { error, loading, isRefreshing, refreshData, staffSession, logoutStaff } =
    useApp();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isStaffAuthenticated = Boolean(staffSession?.authenticated);
  const staffName = staffSession?.staff?.display_name || '';

  const isActive = (path) => location.pathname === path;

  const productWords = BRAND.product.trim().split(/\s+/);
  const productLead = productWords[0] || BRAND.product;
  const productRest = productWords.slice(1).join(' ');

  const handleSignOut = async () => {
    try {
      await logoutStaff();
    } catch {
      // logoutStaff retains session state and displays an error toast
    }
  };

  return (
    <header className="sticky top-0 z-40 bg-white/98 backdrop-blur-md border-b border-[rgba(190,175,135,0.28)] shadow-[0_1px_4px_rgba(20,45,85,0.03)]">
      {/* Backend Connection Error Banner */}
      {error && (
        <div className="bg-[#FBEDEB] border-b border-[#F2CBC6]">
          <div
            role="alert"
            className="px-4 sm:px-6 lg:px-8 py-2 text-xs font-medium text-[#991B1B] flex items-center justify-between gap-3 max-w-7xl mx-auto"
          >
            <div className="flex items-center gap-2">
              <AlertCircle
                className="w-3.5 h-3.5 shrink-0 text-[#C9574E]"
                aria-hidden="true"
              />
              <span>{error}</span>
            </div>
            <button
              type="button"
              onClick={() => refreshData({ silent: true, notifyOnError: true })}
              disabled={loading || isRefreshing}
              className="text-[11px] font-semibold bg-white text-[#991B1B] hover:bg-[#FBEDEB] border border-[#F2CBC6] px-2.5 py-1 rounded-[6px] transition-colors cursor-pointer shrink-0 disabled:opacity-50"
            >
              {loading || isRefreshing ? 'Retrying...' : 'Retry'}
            </button>
          </div>
        </div>
      )}

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between min-h-[62px] py-1.5 gap-2.5">
          {/* Left: University Identity + Divider + Product Brand */}
          <div className="flex items-center min-w-0">
            <Link
              to="/"
              className="hidden min-[440px]:inline-flex items-center min-h-[40px] md:min-h-0 shrink-0 rounded-[6px]"
              aria-label={`${BRAND.university} — ${BRAND.product} Home`}
            >
              {christEmblemUrl ? (
                <img
                  src={christEmblemUrl}
                  alt={BRAND.university}
                  className="h-[42px] w-auto object-contain"
                />
              ) : (
                <span className="text-[12px] sm:text-[13px] font-bold uppercase tracking-[0.06em] text-[#142D55] leading-tight">
                  {BRAND.university}
                </span>
              )}
            </Link>

            <div
              className="hidden min-[440px]:block h-8 w-px bg-[#DFE5F0] mx-3 sm:mx-4 shrink-0"
              aria-hidden="true"
            />

            <Link
              to="/"
              className="min-h-[40px] md:min-h-0 flex items-center gap-2 min-w-0 group rounded-[6px]"
              aria-label={`${BRAND.product} Home`}
            >
              <Droplet
                aria-hidden="true"
                className="w-6 h-6 text-[#142D55] fill-[#142D55]/15 shrink-0"
                strokeWidth={2.2}
              />
              <div className="flex flex-col min-w-0">
                {!christEmblemUrl && (
                  <span className="block min-[440px]:hidden text-[10px] font-bold uppercase tracking-[0.05em] text-[#526075] leading-none mb-0.5">
                    {BRAND.university}
                  </span>
                )}
                <span className="font-heading font-bold text-[15px] sm:text-[16px] leading-tight tracking-tight truncate">
                  <span className="text-[#142D55] group-hover:text-[#193C70] transition-colors">
                    {productLead}
                  </span>
                  {productRest ? (
                    <span className="text-[#8C6F30] ml-1">{productRest}</span>
                  ) : null}
                </span>
                <span className="text-[10px] sm:text-[11px] text-[#526075] font-medium leading-tight truncate">
                  {BRAND.tagline}
                </span>
              </div>
            </Link>
          </div>

          {/* Right: Desktop Navigation Actions */}
          <nav
            className="hidden md:flex items-center gap-2.5 shrink-0"
            aria-label="Main navigation"
          >
            <Link
              to="/"
              aria-current={isActive('/') ? 'page' : undefined}
              className={`wh-btn-navy h-[34px] px-3.5 rounded-[7px] text-[12px] inline-flex items-center gap-1.5 ${
                isActive('/') ? 'ring-2 ring-[#C4A45C]/55' : 'opacity-95 hover:opacity-100'
              }`}
            >
              <LayoutDashboard className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
              <span>Dashboard</span>
            </Link>

            <Link
              to="/report"
              aria-current={isActive('/report') || location.pathname.startsWith('/report/') ? 'page' : undefined}
              className={`wh-btn-secondary h-[34px] px-3.5 rounded-[7px] text-[12px] font-semibold inline-flex items-center gap-1.5 ${
                isActive('/report') || location.pathname.startsWith('/report/')
                  ? 'border-[#193C70] bg-[#EAF1FA]/60 text-[#142D55]'
                  : 'text-[#142D55]'
              }`}
            >
              <AlertCircle className="w-3.5 h-3.5 text-[#C9574E] shrink-0" aria-hidden="true" />
              <span>Report Issue</span>
            </Link>

            {isStaffAuthenticated ? (
              <div className="flex items-center gap-2">
                <Link
                  to="/staff"
                  aria-current={isActive('/staff') ? 'page' : undefined}
                  className={`h-[34px] px-3.5 rounded-[7px] text-[12px] font-semibold inline-flex items-center gap-1.5 border transition-colors ${
                    isActive('/staff')
                      ? 'bg-[#142D55] text-white border-[#142D55]'
                      : 'bg-[#E8F5EC] text-[#1D6B3D] border-[#C5E6CF] hover:bg-[#DCF0E2]'
                  }`}
                >
                  <UserRound className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>{staffName || 'Staff'}</span>
                </Link>

                <button
                  type="button"
                  onClick={handleSignOut}
                  title="Sign out of staff session"
                  aria-label="Sign out"
                  className="h-[34px] w-[34px] inline-flex items-center justify-center rounded-[7px] border border-[rgba(190,175,135,0.42)] bg-white text-[#526075] hover:text-[#C9574E] hover:bg-[#FBEDEB] hover:border-[#F2CBC6] transition-colors cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </div>
            ) : (
              <Link
                to="/staff"
                aria-current={isActive('/staff') ? 'page' : undefined}
                className={`wh-btn-secondary h-[34px] px-3.5 rounded-[7px] text-[12px] inline-flex items-center gap-1.5 ${
                  isActive('/staff')
                    ? 'border-[#193C70] bg-[#EAF1FA]/60 text-[#142D55]'
                    : 'text-[#634E22]'
                }`}
              >
                <UserRound
                  className="w-3.5 h-3.5 text-[#9A7B38] shrink-0"
                  aria-hidden="true"
                />
                <span>Staff Login</span>
              </Link>
            )}
          </nav>

          {/* Mobile Hamburger Button (40px+ touch target) */}
          <div className="flex items-center md:hidden">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="min-h-[40px] min-w-[40px] p-2 rounded-[7px] text-[#142D55] hover:bg-[#EAF1FA]/60 border border-transparent hover:border-[rgba(190,175,135,0.35)] transition-colors inline-flex items-center justify-center cursor-pointer"
              aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? (
                <X className="w-5 h-5" aria-hidden="true" />
              ) : (
                <Menu className="w-5 h-5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile Drawer Menu */}
      {mobileMenuOpen && (
        <div className="md:hidden border-t border-[rgba(190,175,135,0.28)] bg-white px-4 pt-3 pb-4 space-y-2">
          <Link
            to="/"
            onClick={() => setMobileMenuOpen(false)}
            aria-current={isActive('/') ? 'page' : undefined}
            className={`min-h-[42px] flex items-center gap-2.5 px-3.5 py-2 rounded-[7px] text-xs font-semibold ${
              isActive('/')
                ? 'wh-btn-navy text-white'
                : 'text-[#142D55] hover:bg-[#EAF1FA]/60'
            }`}
          >
            <LayoutDashboard className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>Dashboard</span>
          </Link>

          <Link
            to="/report"
            onClick={() => setMobileMenuOpen(false)}
            aria-current={isActive('/report') ? 'page' : undefined}
            className={`min-h-[42px] flex items-center gap-2.5 px-3.5 py-2 rounded-[7px] text-xs font-semibold ${
              isActive('/report')
                ? 'wh-btn-navy text-white'
                : 'text-[#142D55] bg-[#F5F0E4]/70 hover:bg-[#F5F0E4]'
            }`}
          >
            <AlertCircle
              className="w-4 h-4 text-[#C9574E] shrink-0"
              aria-hidden="true"
            />
            <span>Report Issue</span>
          </Link>

          <Link
            to="/staff"
            onClick={() => setMobileMenuOpen(false)}
            aria-current={isActive('/staff') ? 'page' : undefined}
            className={`min-h-[42px] flex items-center gap-2.5 px-3.5 py-2 rounded-[7px] text-xs font-semibold ${
              isActive('/staff')
                ? 'wh-btn-navy text-white'
                : 'text-[#142D55] hover:bg-[#EAF1FA]/60 border border-[rgba(190,175,135,0.35)]'
            }`}
          >
            <UserRound
              className="w-4 h-4 text-[#9A7B38] shrink-0"
              aria-hidden="true"
            />
            <span>{isStaffAuthenticated ? staffName || 'Staff Desk' : 'Staff Login'}</span>
          </Link>

          {isStaffAuthenticated && (
            <div className="pt-2.5 border-t border-[rgba(190,175,135,0.28)] flex items-center justify-between px-2 text-xs">
              <span className="text-[#526075] font-medium truncate">
                Signed in: {staffName || 'Staff'}
              </span>
              <button
                type="button"
                onClick={() => {
                  void handleSignOut();
                  setMobileMenuOpen(false);
                }}
                className="min-h-[40px] px-2.5 inline-flex items-center gap-1.5 text-[#C9574E] font-semibold hover:underline cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Sign Out</span>
              </button>
            </div>
          )}
        </div>
      )}
    </header>
  );
}

export default Navbar;
