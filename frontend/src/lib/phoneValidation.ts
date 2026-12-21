/**
 * Validates and normalizes Indian mobile numbers and extensible international E.164 phone numbers.
 * Mirrors backend `normalize_reporter_phone` in `app/schemas/report.py`.
 */
export function normalizeReporterPhone(raw: string | null | undefined): string | null {
  if (raw === null || raw === undefined) return null;
  const cleaned = raw.trim().replace(/[\s\-()]+/g, '');
  if (!cleaned) return null;

  if (/^0?[6-9]\d{9}$/.test(cleaned)) {
    return `+91${cleaned.slice(-10)}`;
  }
  if (/^(?:\+?91)[6-9]\d{9}$/.test(cleaned)) {
    return `+91${cleaned.slice(-10)}`;
  }
  if (/^\+[1-9]\d{7,14}$/.test(cleaned)) {
    return cleaned;
  }

  return null;
}

export function validateReporterPhone(
  raw: string | null | undefined,
  options: { required?: boolean } = {}
): { valid: boolean; normalized: string | null; error: string | null } {
  const trimmed = (raw ?? '').trim();
  if (!trimmed) {
    if (options.required) {
      return {
        valid: false,
        normalized: null,
        error: 'Contact mobile number is required so a verified owner can coordinate safe handover.',
      };
    }
    return { valid: true, normalized: null, error: null };
  }

  const normalized = normalizeReporterPhone(trimmed);
  if (!normalized) {
    return {
      valid: false,
      normalized: null,
      error:
        'Please enter a valid 10-digit Indian mobile number (e.g. +91 9876543210) or international E.164 number.',
    };
  }

  return { valid: true, normalized, error: null };
}
