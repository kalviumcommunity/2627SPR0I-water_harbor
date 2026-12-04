import { useState, useMemo, useEffect } from 'react';
import { Search, Filter, RotateCcw, X, Droplets, AlertCircle } from 'lucide-react';
import { useApp } from '../context/useApp';
import WaterPointCard from '../components/WaterPointCard';
import StatusTile from '../components/StatusTile';
import HeroBanner from '../components/dashboard/HeroBanner';
import BlockSection from '../components/dashboard/BlockSection';
import ReportIssueCard from '../components/dashboard/ReportIssueCard';
import HydrationReminderCard from '../components/dashboard/HydrationReminderCard';
import WhatsAppReportCard from '../components/dashboard/WhatsAppReportCard';
import { summarizeBlocks } from '../lib/blockSummary';
import { STAFF_REFRESH_INTERVAL_MS, startDashboardPolling } from '../lib/reliability';
import {
  WATER_POINT_TYPE_OPTIONS,
  filterWaterPointsStructured,
  getAllBlockDescendantIds,
  getDescendantLocationIds,
  getFloorFilterOptions,
} from '../lib/locationFilters';

/**
 * DirectoryPage ("/")
 * Public student discovery board with institutional dashboard summary,
 * structured campus location & type filters, anonymous "I've noticed this too"
 * confirmation, and visibility-aware background sync.
 */
export function DirectoryPage() {
  const {
    activeWaterPoints,
    campusLocations,
    activeReportsMap,
    resolvedReportsMap,
    confirmedReportIds,
    confirmReportAction,
    stats,
    loading,
    isRefreshing,
    error,
    refreshData,
  } = useApp();

  const [activeFilter, setActiveFilter] = useState('all'); // 'all' | 'reported' | 'resolved' | 'none'
  const [selectedBlockId, setSelectedBlockId] = useState('ALL');
  const [selectedFloorId, setSelectedFloorId] = useState('ALL');
  const [selectedBuildingId, setSelectedBuildingId] = useState('ALL');
  const [selectedAreaId, setSelectedAreaId] = useState('ALL');
  const [selectedType, setSelectedType] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // Keep student directory synced across clients (confirmations, repairs, water points)
  useEffect(() => {
    return startDashboardPolling(() => {
      void refreshData({ silent: true });
    }, STAFF_REFRESH_INTERVAL_MS);
  }, [refreshData]);

  const blocks = useMemo(
    () =>
      campusLocations
        .filter((l) => l.location_type === 'block')
        .sort((a, b) =>
          String(a.name || '').localeCompare(String(b.name || ''), undefined, {
            numeric: true,
            sensitivity: 'base',
          })
        ),
    [campusLocations]
  );

  const selectedBlockDescendants = useMemo(
    () =>
      selectedBlockId !== 'ALL' && selectedBlockId !== 'OTHER'
        ? getDescendantLocationIds(campusLocations, selectedBlockId)
        : null,
    [campusLocations, selectedBlockId]
  );

  const allBlockDescendants = useMemo(
    () =>
      selectedBlockId === 'OTHER'
        ? getAllBlockDescendantIds(campusLocations)
        : null,
    [campusLocations, selectedBlockId]
  );

  const buildings = useMemo(
    () =>
      campusLocations
        .filter((l) => {
          if (l.location_type !== 'building' && l.location_type !== 'facility') {
            return false;
          }
          if (selectedBlockDescendants && !selectedBlockDescendants.has(l.id)) {
            return false;
          }
          if (allBlockDescendants && allBlockDescendants.has(l.id)) {
            return false;
          }
          return true;
        })
        .sort((a, b) =>
          String(a.name || '').localeCompare(String(b.name || ''), undefined, {
            numeric: true,
            sensitivity: 'base',
          })
        ),
    [campusLocations, selectedBlockDescendants, allBlockDescendants]
  );

  const effectiveBuildingId =
    selectedBuildingId !== 'ALL' &&
    !buildings.some((b) => String(b.id) === String(selectedBuildingId))
      ? 'ALL'
      : selectedBuildingId;

  const floorOptions = useMemo(
    () => getFloorFilterOptions(campusLocations, selectedBlockId, effectiveBuildingId),
    [campusLocations, selectedBlockId, effectiveBuildingId]
  );

  const effectiveFloorId =
    selectedFloorId !== 'ALL' && !floorOptions.some((f) => f.value === selectedFloorId)
      ? 'ALL'
      : selectedFloorId;

  const areas = useMemo(() => {
    const scopeRootId =
      effectiveBuildingId !== 'ALL'
        ? effectiveBuildingId
        : selectedBlockId !== 'ALL' && selectedBlockId !== 'OTHER'
        ? selectedBlockId
        : null;
    const scopeDescendants = scopeRootId
      ? getDescendantLocationIds(campusLocations, scopeRootId)
      : null;

    return campusLocations
      .filter((l) => {
        if (l.location_type !== 'indoor_area' && l.location_type !== 'outdoor_area') {
          return false;
        }
        if (scopeDescendants && !scopeDescendants.has(l.id)) {
          return false;
        }
        if (
          effectiveBuildingId === 'ALL' &&
          allBlockDescendants &&
          allBlockDescendants.has(l.id)
        ) {
          return false;
        }
        return true;
      })
      .sort((a, b) =>
        String(a.name || '').localeCompare(String(b.name || ''), undefined, {
          numeric: true,
          sensitivity: 'base',
        })
      );
  }, [campusLocations, selectedBlockId, effectiveBuildingId, allBlockDescendants]);

  const effectiveAreaId =
    selectedAreaId !== 'ALL' &&
    !areas.some((a) => String(a.id) === String(selectedAreaId))
      ? 'ALL'
      : selectedAreaId;

  const hasStructuredFilters =
    blocks.length > 0 || floorOptions.length > 0 || buildings.length > 0 || areas.length > 0;

  // Water points matching location, type, and search filters (before status tab filter)
  const scopedWaterPoints = useMemo(() => {
    return filterWaterPointsStructured({
      waterPoints: activeWaterPoints,
      campusLocations,
      activeReportsMap,
      resolvedReportsMap,
      activeFilter: 'all',
      selectedBlockId,
      selectedFloorId: effectiveFloorId,
      selectedBuildingId: effectiveBuildingId,
      selectedAreaId: effectiveAreaId,
      selectedType,
      selectedActiveState: 'active',
      searchQuery,
    });
  }, [
    activeWaterPoints,
    campusLocations,
    activeReportsMap,
    resolvedReportsMap,
    selectedBlockId,
    effectiveFloorId,
    effectiveBuildingId,
    effectiveAreaId,
    selectedType,
    searchQuery,
  ]);

  const tabStats = useMemo(() => {
    let reportedUnavailable = 0;
    let staffConfirmedResolved = 0;
    let noRecentReport = 0;

    for (const wp of scopedWaterPoints) {
      if (activeReportsMap.has(wp.id)) {
        reportedUnavailable += 1;
      } else if (resolvedReportsMap.has(wp.id)) {
        staffConfirmedResolved += 1;
      } else {
        noRecentReport += 1;
      }
    }

    return {
      total: scopedWaterPoints.length,
      reportedUnavailable,
      staffConfirmedResolved,
      noRecentReport,
    };
  }, [scopedWaterPoints, activeReportsMap, resolvedReportsMap]);

  const filteredWaterPoints = useMemo(() => {
    return filterWaterPointsStructured({
      waterPoints: activeWaterPoints,
      campusLocations,
      activeReportsMap,
      resolvedReportsMap,
      activeFilter,
      selectedBlockId,
      selectedFloorId: effectiveFloorId,
      selectedBuildingId: effectiveBuildingId,
      selectedAreaId: effectiveAreaId,
      selectedType,
      selectedActiveState: 'active',
      searchQuery,
    });
  }, [
    activeWaterPoints,
    campusLocations,
    activeReportsMap,
    resolvedReportsMap,
    activeFilter,
    selectedBlockId,
    effectiveFloorId,
    effectiveBuildingId,
    effectiveAreaId,
    selectedType,
    searchQuery,
  ]);

  const anyFilterActive =
    activeFilter !== 'all' ||
    selectedBlockId !== 'ALL' ||
    effectiveFloorId !== 'ALL' ||
    effectiveBuildingId !== 'ALL' ||
    effectiveAreaId !== 'ALL' ||
    selectedType !== 'ALL' ||
    Boolean(searchQuery.trim());

  const blockSummary = useMemo(
    () =>
      summarizeBlocks({
        campusLocations,
        waterPoints: activeWaterPoints,
        activeReportsMap,
        resolvedReportsMap,
      }),
    [campusLocations, activeWaterPoints, activeReportsMap, resolvedReportsMap]
  );

  const handleSelectBlock = (block) => {
    if (!block) return;
    if (block.id === 'other') {
      setSelectedBlockId('OTHER');
    } else {
      setSelectedBlockId(String(block.id));
    }
    setSelectedFloorId('ALL');
    setSelectedBuildingId('ALL');
    setSelectedAreaId('ALL');

    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    document
      .getElementById('discovery-section')
      ?.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth' });
  };

  const resetAllFilters = () => {
    setActiveFilter('all');
    setSelectedBlockId('ALL');
    setSelectedFloorId('ALL');
    setSelectedBuildingId('ALL');
    setSelectedAreaId('ALL');
    setSelectedType('ALL');
    setSearchQuery('');
  };

  return (
    <div className="pb-14 pt-3 sm:pt-4">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-3.5 sm:space-y-4">
        {/* ── 1. Hero Banner ─────────────────────────────────────────────── */}
        <HeroBanner />

        {/* ── 2. Campus Overview Stat Cards ──────────────────────────────── */}
        <section aria-label="Campus Overview Statistics">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 mb-3">
            <div>
              <h2 className="text-base sm:text-lg font-bold font-heading text-[#102454]">
                Campus Overview
              </h2>
              <p className="text-xs text-[#5A6B87]">
                Latest human-reported status across campus facilities (not sensor-verified)
              </p>
            </div>
            <div className="text-[11px] text-[#8C9CB3] font-medium hidden sm:block">
              Click any metric to filter the directory
            </div>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <StatusTile
              id="filter-tile-all"
              label="Total Water Points"
              count={stats.total}
              type="all"
              description="Monitored across campus"
              active={activeFilter === 'all'}
              onClick={() => setActiveFilter('all')}
            />
            <StatusTile
              id="filter-tile-resolved"
              label="Staff Resolved"
              count={stats.staffConfirmedResolved}
              type="resolved"
              description="Staff confirmed issue addressed"
              active={activeFilter === 'resolved'}
              onClick={() => setActiveFilter('resolved')}
            />
            <StatusTile
              id="filter-tile-none"
              label="Unknown / No Recent Report"
              count={stats.noRecentReport}
              type="none"
              description="No current issue report submitted"
              active={activeFilter === 'none'}
              onClick={() => setActiveFilter('none')}
            />
            <StatusTile
              id="filter-tile-reported"
              label="Reported Unavailable"
              count={stats.reportedUnavailable}
              type="reported"
              description="Student reports pending repair"
              active={activeFilter === 'reported'}
              onClick={() => setActiveFilter('reported')}
            />
          </div>
        </section>

        {/* ── 2b. Water Points by Block ──────────────────────────────────── */}
        <BlockSection
          summary={blockSummary}
          loading={loading}
          selectedBlockId={selectedBlockId}
          onSelectBlock={handleSelectBlock}
        />

        {/* ── 2c. Action & Reminder Cards ────────────────────────────────── */}
        <section
          aria-label="Campus Hydration Actions"
          className="grid grid-cols-1 md:grid-cols-2 gap-3"
        >
          <ReportIssueCard />
          <HydrationReminderCard />
        </section>

        {/* ── 2d. WhatsApp Quick Report with QR Code ────────────────────── */}
        <WhatsAppReportCard />

        {/* ── 3. Water Points Directory ──────────────────────────────────── */}
        <section
          id="discovery-section"
          aria-label="Water Points Directory"
          className="space-y-3.5 pt-1"
        >
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-[15px] sm:text-[17px] font-bold font-heading text-[#142D55] tracking-tight">
                  Water Points Directory
                </h2>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-[#EAF1FA] text-[#142D55] border border-[rgba(40,85,138,0.14)] tabular-nums">
                  {activeWaterPoints.length}
                </span>
              </div>
              <p className="text-[11px] sm:text-xs text-[#526075] mt-0.5">
                Search individual stations, filter by location or category, and review recent maintenance
              </p>
            </div>

            {/* Segmented Status Pill Control */}
            <div className="inline-flex flex-wrap items-center gap-1 p-1 bg-white border border-[rgba(190,175,135,0.34)] rounded-[8px] text-[11px] shadow-[0_1px_3px_rgba(25,45,75,0.03)] self-start lg:self-auto">
              <button
                type="button"
                onClick={() => setActiveFilter('all')}
                className={`min-h-[40px] md:min-h-[30px] px-2.5 py-1.5 rounded-[6px] font-medium transition-colors cursor-pointer tabular-nums ${
                  activeFilter === 'all'
                    ? 'wh-btn-navy text-white font-semibold'
                    : 'text-[#526075] hover:text-[#142D55] hover:bg-[#F8F9FC]'
                }`}
              >
                All ({tabStats.total})
              </button>
              <button
                type="button"
                onClick={() => setActiveFilter('resolved')}
                className={`min-h-[40px] md:min-h-[30px] px-2.5 py-1.5 rounded-[6px] font-medium transition-colors cursor-pointer tabular-nums ${
                  activeFilter === 'resolved'
                    ? 'bg-[#E8F5EC] text-[#1E6B3E] border border-[#C5E6CF] font-semibold'
                    : 'text-[#526075] hover:text-[#25834C] hover:bg-[#F8F9FC]'
                }`}
              >
                Resolved ({tabStats.staffConfirmedResolved})
              </button>
              <button
                type="button"
                onClick={() => setActiveFilter('none')}
                className={`min-h-[40px] md:min-h-[30px] px-2.5 py-1.5 rounded-[6px] font-medium transition-colors cursor-pointer tabular-nums ${
                  activeFilter === 'none'
                    ? 'bg-[#FDF5E1] text-[#8A6108] border border-[#F3DFAD] font-semibold'
                    : 'text-[#526075] hover:text-[#9A6E0C] hover:bg-[#F8F9FC]'
                }`}
              >
                No Report ({tabStats.noRecentReport})
              </button>
              <button
                type="button"
                onClick={() => setActiveFilter('reported')}
                className={`min-h-[40px] md:min-h-[30px] px-2.5 py-1.5 rounded-[6px] font-medium transition-colors cursor-pointer tabular-nums ${
                  activeFilter === 'reported'
                    ? 'bg-[#FBEDEB] text-[#991B1B] border border-[#F2CBC6] font-semibold'
                    : 'text-[#526075] hover:text-[#C9574E] hover:bg-[#F8F9FC]'
                }`}
              >
                Reported ({tabStats.reportedUnavailable})
              </button>
            </div>
          </div>

          {/* Integrated Search + Structured Filters Toolbar */}
          <div className="rounded-[10px] bg-white border border-[rgba(190,175,135,0.28)] p-3 space-y-2.5 shadow-[0_2px_6px_rgba(25,45,75,0.035)]">
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
              {/* Search Input */}
              <div className="relative flex-1">
                <Search
                  aria-hidden="true"
                  className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#68758A] pointer-events-none"
                />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by dispenser name, room, area, or building..."
                  aria-label="Search water points"
                  className="w-full min-h-[40px] md:min-h-[38px] pl-9 pr-9 py-2 bg-[#F8F9FC] text-[#142D55] border border-[rgba(190,175,135,0.34)] rounded-[7px] text-xs sm:text-[13px] focus:bg-white focus:border-[#193C70] focus:ring-1 focus:ring-[#193C70] placeholder:text-[#68758A] transition-colors"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery('')}
                    aria-label="Clear search query"
                    className="absolute right-1.5 top-1/2 -translate-y-1/2 min-h-[40px] min-w-[40px] md:min-h-[28px] md:min-w-[28px] p-1 rounded inline-flex items-center justify-center text-[#68758A] hover:text-[#142D55] hover:bg-[#EAF1FA] cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>

              {/* Category/Type Filter */}
              <select
                aria-label="Filter by water point category"
                value={selectedType}
                onChange={(e) => setSelectedType(e.target.value)}
                className="min-h-[40px] md:min-h-[38px] py-2 px-3 bg-[#F8F9FC] text-[#142D55] border border-[rgba(190,175,135,0.34)] rounded-[7px] text-xs font-medium focus:bg-white focus:border-[#193C70] focus:ring-1 focus:ring-[#193C70] cursor-pointer"
              >
                <option value="ALL">All Types</option>
                {WATER_POINT_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              {/* Refresh Button */}
              <button
                type="button"
                onClick={() => refreshData({ silent: true, notifyOnError: true })}
                disabled={loading || isRefreshing}
                title="Refresh live status from API"
                aria-label="Refresh status data"
                className="min-h-[40px] min-w-[40px] md:min-h-[38px] md:min-w-[38px] p-2 bg-[#F8F9FC] hover:bg-[#EAF1FA] border border-[rgba(190,175,135,0.34)] rounded-[7px] text-[#142D55] transition-colors cursor-pointer flex items-center justify-center shrink-0 disabled:opacity-50"
              >
                <RotateCcw
                  aria-hidden="true"
                  className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`}
                />
              </button>
            </div>

            {hasStructuredFilters && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 pt-2 border-t border-[#EDF1F7]">
                <select
                  aria-label="Filter by block"
                  value={selectedBlockId}
                  onChange={(e) => {
                    setSelectedBlockId(e.target.value);
                    setSelectedBuildingId('ALL');
                    setSelectedFloorId('ALL');
                    setSelectedAreaId('ALL');
                  }}
                  disabled={blocks.length === 0}
                  className="min-h-[40px] md:min-h-[36px] py-1.5 px-2.5 bg-[#F8F9FC] text-[#142D55] border border-[rgba(190,175,135,0.32)] rounded-[7px] text-xs font-medium focus:bg-white focus:border-[#193C70] cursor-pointer disabled:opacity-50"
                >
                  <option value="ALL">All Blocks</option>
                  {blocks.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                  {(blockSummary.unassigned || selectedBlockId === 'OTHER') && (
                    <option value="OTHER">Other locations</option>
                  )}
                </select>

                <select
                  aria-label="Filter by building or facility"
                  value={effectiveBuildingId}
                  onChange={(e) => {
                    setSelectedBuildingId(e.target.value);
                    setSelectedFloorId('ALL');
                    setSelectedAreaId('ALL');
                  }}
                  disabled={buildings.length === 0}
                  className="min-h-[40px] md:min-h-[36px] py-1.5 px-2.5 bg-[#F8F9FC] text-[#142D55] border border-[rgba(190,175,135,0.32)] rounded-[7px] text-xs font-medium focus:bg-white focus:border-[#193C70] cursor-pointer disabled:opacity-50"
                >
                  <option value="ALL">All Buildings / Facilities</option>
                  {buildings.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Filter by floor"
                  value={effectiveFloorId}
                  onChange={(e) => setSelectedFloorId(e.target.value)}
                  disabled={floorOptions.length === 0}
                  className="min-h-[40px] md:min-h-[36px] py-1.5 px-2.5 bg-[#F8F9FC] text-[#142D55] border border-[rgba(190,175,135,0.32)] rounded-[7px] text-xs font-medium focus:bg-white focus:border-[#193C70] cursor-pointer disabled:opacity-50"
                >
                  <option value="ALL">All Floors</option>
                  {floorOptions.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Filter by area"
                  value={effectiveAreaId}
                  onChange={(e) => setSelectedAreaId(e.target.value)}
                  disabled={areas.length === 0}
                  className="min-h-[40px] md:min-h-[36px] py-1.5 px-2.5 bg-[#F8F9FC] text-[#142D55] border border-[rgba(190,175,135,0.32)] rounded-[7px] text-xs font-medium focus:bg-white focus:border-[#193C70] cursor-pointer disabled:opacity-50"
                >
                  <option value="ALL">All Areas</option>
                  {areas.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* Showing Count Summary & Reset Link */}
          {!loading && (
            <div className="flex items-center justify-between text-xs text-[#526075] px-1">
              <span>
                Showing{' '}
                <strong className="text-[#142D55] font-semibold tabular-nums">
                  {filteredWaterPoints.length}
                </strong>{' '}
                of <span className="tabular-nums">{activeWaterPoints.length}</span> stations
              </span>

              {anyFilterActive && (
                <button
                  type="button"
                  onClick={resetAllFilters}
                  className="min-h-[40px] md:min-h-0 px-1 inline-flex items-center gap-1 text-xs font-semibold text-[#C9574E] hover:underline cursor-pointer"
                >
                  <X className="w-3 h-3" aria-hidden="true" />
                  <span>Reset filters</span>
                </button>
              )}
            </div>
          )}

          {/* Water Points Grid */}
          {loading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 desk:grid-cols-3 gap-3.5">
              {[1, 2, 3, 4, 5, 6].map((n) => (
                <div
                  key={n}
                  className="rounded-[10px] bg-white border border-[rgba(190,175,135,0.22)] p-4 sm:p-5 animate-pulse space-y-3"
                >
                  <div className="flex justify-between items-center">
                    <div className="w-20 h-4 bg-[#EAF1FA] rounded" />
                    <div className="w-24 h-4 bg-[#EAF1FA] rounded-full" />
                  </div>
                  <div className="w-3/4 h-5 bg-[#EAF1FA] rounded" />
                  <div className="w-1/2 h-3.5 bg-[#F1F5F9] rounded" />
                  <div className="w-full h-10 bg-[#F8F9FC] rounded-[8px]" />
                </div>
              ))}
            </div>
          ) : error && activeWaterPoints.length === 0 ? (
            <div
              role="alert"
              className="text-center py-12 px-4 wh-card !border-[#F2CBC6] max-w-md mx-auto space-y-2.5"
            >
              <div className="w-10 h-10 rounded-full bg-[#FBEDEB] border border-[#F2CBC6] flex items-center justify-center mx-auto text-[#C9574E]">
                <AlertCircle className="w-4 h-4" aria-hidden="true" />
              </div>
              <h3 className="text-sm font-bold font-heading text-[#142D55]">
                Backend Unavailable
              </h3>
              <p className="text-xs text-[#526075]">{error}</p>
              <button
                type="button"
                onClick={() => refreshData()}
                className="mt-1 px-4 py-2 wh-btn-navy text-xs cursor-pointer"
              >
                Retry Connection
              </button>
            </div>
          ) : activeWaterPoints.length === 0 ? (
            <div className="text-center py-12 px-4 wh-card max-w-sm mx-auto space-y-2.5">
              <div className="w-10 h-10 rounded-full bg-[#EAF1FA] border border-[rgba(40,85,138,0.14)] flex items-center justify-center mx-auto text-[#28558A]">
                <Droplets className="w-4 h-4" aria-hidden="true" />
              </div>
              <h3 className="text-sm font-bold font-heading text-[#142D55]">
                No water points registered
              </h3>
              <p className="text-xs text-[#526075]">
                No campus water points have been added to the database yet.
              </p>
            </div>
          ) : filteredWaterPoints.length === 0 ? (
            <div className="text-center py-12 px-4 wh-card max-w-sm mx-auto space-y-2.5">
              <div className="w-10 h-10 rounded-full bg-[#EAF1FA] border border-[rgba(40,85,138,0.14)] flex items-center justify-center mx-auto text-[#28558A]">
                <Filter className="w-4 h-4" aria-hidden="true" />
              </div>
              <h3 className="text-sm font-bold font-heading text-[#142D55]">
                No matching water points
              </h3>
              <p className="text-xs text-[#526075]">
                No stations match your current search query or active filter settings.
              </p>
              <button
                type="button"
                onClick={resetAllFilters}
                className="mt-1 min-h-[40px] md:min-h-0 px-4 py-2 wh-btn-navy text-xs cursor-pointer"
              >
                Clear all filters
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 desk:grid-cols-3 gap-3.5">
              {filteredWaterPoints.map((wp) => {
                const activeRep = activeReportsMap.get(wp.id);
                return (
                  <WaterPointCard
                    key={wp.id}
                    waterPoint={wp}
                    activeReport={activeRep}
                    recentResolvedReport={resolvedReportsMap.get(wp.id)}
                    isConfirmed={activeRep ? confirmedReportIds.has(activeRep.id) : false}
                    onConfirmReport={confirmReportAction}
                  />
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default DirectoryPage;
