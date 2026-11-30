/**
 * Utility functions for friendly relative and absolute timestamp formatting,
 * and report ageing indicators (BL-5.4).
 */

export function formatRelativeTime(dateInput) {
  if (!dateInput) return '';
  const date = typeof dateInput === 'string' ? new Date(dateInput) : dateInput;
  if (isNaN(date.getTime())) return '';

  const now = new Date();
  const diffInSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);

  if (diffInSeconds < 60) {
    return 'just now';
  }
  const diffInMinutes = Math.floor(diffInSeconds / 60);
  if (diffInMinutes < 60) {
    return `${diffInMinutes}m ago`;
  }
  const diffInHours = Math.floor(diffInMinutes / 60);
  if (diffInHours < 24) {
    return `${diffInHours}h ago`;
  }
  const diffInDays = Math.floor(diffInHours / 24);
  if (diffInDays === 1) {
    return 'yesterday';
  }
  if (diffInDays < 30) {
    return `${diffInDays}d ago`;
  }
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

export function formatDateTime(dateInput) {
  if (!dateInput) return '';
  const date = typeof dateInput === 'string' ? new Date(dateInput) : dateInput;
  if (isNaN(date.getTime())) return '';

  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

/**
 * Categorize report age into visual urgency tiers (BL-5.4).
 * - Recent: < 2 hours (slate/blue)
 * - Moderate: 2 - 24 hours (amber)
 * - Urgent: 24 - 48 hours (orange)
 * - Overdue: > 48 hours (rose/red)
 */
export function getReportAgeingTier(dateInput) {
  if (!dateInput) return null;
  const date = typeof dateInput === 'string' ? new Date(dateInput) : dateInput;
  if (isNaN(date.getTime())) return null;

  const now = new Date();
  const diffInHours = (now.getTime() - date.getTime()) / (1000 * 60 * 60);

  if (diffInHours < 2) {
    return {
      tier: 'recent',
      label: 'Recent (<2h)',
      bgClass: 'bg-slate-100 text-slate-700 border-slate-300',
      badgeColor: '#64748B',
      hours: diffInHours,
    };
  }
  if (diffInHours < 24) {
    return {
      tier: 'moderate',
      label: 'Aging (2-24h)',
      bgClass: 'bg-amber-50 text-amber-800 border-amber-300',
      badgeColor: '#D97706',
      hours: diffInHours,
    };
  }
  if (diffInHours < 48) {
    return {
      tier: 'urgent',
      label: 'Urgent (>24h)',
      bgClass: 'bg-orange-50 text-orange-800 border-orange-300',
      badgeColor: '#EA580C',
      hours: diffInHours,
    };
  }
  return {
    tier: 'overdue',
    label: 'Overdue (>48h)',
    bgClass: 'bg-rose-50 text-rose-800 border-rose-300',
    badgeColor: '#E11D48',
    hours: diffInHours,
  };
}
