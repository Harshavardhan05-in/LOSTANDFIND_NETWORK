export interface ClaimableReportLike {
  id?: string;
  type?: string | null;
  user_id?: string | null;
}

/**
 * Determine whether the current user is allowed to initiate an ownership claim
 * against a given report under FindNest's claim eligibility rules:
 * - Only FOUND reports can be claimed (never LOST reports).
 * - A user can never claim a report they created.
 */
export function canClaimReport(
  report: ClaimableReportLike | null | undefined,
  currentUserId: string | null | undefined
): boolean {
  if (!report || String(report.type || '').toLowerCase() !== 'found') {
    return false;
  }
  if (report.user_id && currentUserId && String(report.user_id) === String(currentUserId)) {
    return false;
  }
  return true;
}

export function getIneligibleClaimReason(
  report: ClaimableReportLike | null | undefined,
  currentUserId: string | null | undefined
): string | null {
  if (!report) {
    return 'Selected report is unavailable.';
  }
  if (String(report.type || '').toLowerCase() !== 'found') {
    return 'Only Found item reports can be claimed. Lost item reports cannot receive ownership claims.';
  }
  if (report.user_id && currentUserId && String(report.user_id) === String(currentUserId)) {
    return 'You cannot claim a report that you created.';
  }
  return null;
}
