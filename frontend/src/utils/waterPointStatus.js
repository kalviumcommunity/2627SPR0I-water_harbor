export function getCardStatusMeta(serverStatus, activeReport, recentResolvedReport) {
  if (serverStatus === 'reported_unavailable' || activeReport) {
    return {
      computedStatus: 'reported_unavailable',
      statusLabel: 'Reported unavailable',
      badgeStyle: 'bg-[#FBEDEB] text-[#991B1B] border-[#F2CBC6]',
      dotColor: 'bg-[#C9574E]',
    };
  }
  if (serverStatus === 'staff_confirmed_resolved' || recentResolvedReport) {
    return {
      computedStatus: 'staff_confirmed_resolved',
      statusLabel: 'Staff-confirmed resolved',
      badgeStyle: 'bg-[#E8F5EC] text-[#1E6B3E] border-[#C5E6CF]',
      dotColor: 'bg-[#25834C]',
    };
  }
  return {
    computedStatus: 'no_recent_report',
    statusLabel: 'No recent report',
    badgeStyle: 'bg-[#FEF7EA] text-[#92600A] border-[#FCE1B5]',
    dotColor: 'bg-[#D58A00]',
  };
}
