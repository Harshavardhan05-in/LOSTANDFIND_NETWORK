export const APP_NAME = 'FindNest';
export const APP_TAGLINE = 'Lost something? Find your way back.';

export const CATEGORIES = [
  { id: 'electronics', uuid: '00000000-0000-0000-0000-000000000001', name: 'Electronics', icon: 'Smartphone' },
  { id: 'bags-luggage', uuid: '00000000-0000-0000-0000-000000000002', name: 'Bags & Luggage', icon: 'Briefcase' },
  { id: 'wallets-money', uuid: '00000000-0000-0000-0000-000000000003', name: 'Wallets & Money', icon: 'Wallet' },
  { id: 'documents-ids', uuid: '00000000-0000-0000-0000-000000000004', name: 'Documents & IDs', icon: 'FileText' },
  { id: 'jewellery-watches', uuid: '00000000-0000-0000-0000-000000000005', name: 'Jewellery & Watches', icon: 'Watch' },
  { id: 'keys', uuid: '00000000-0000-0000-0000-000000000006', name: 'Keys', icon: 'Key' },
  { id: 'clothing-accessories', uuid: '00000000-0000-0000-0000-000000000007', name: 'Clothing & Accessories', icon: 'Shirt' },
  { id: 'books-stationery', uuid: '00000000-0000-0000-0000-000000000008', name: 'Books & Stationery', icon: 'BookOpen' },
  { id: 'vehicles-accessories', uuid: '00000000-0000-0000-0000-000000000009', name: 'Vehicles & Accessories', icon: 'Car' },
  { id: 'other', uuid: '00000000-0000-0000-0000-000000000010', name: 'Other / Miscellaneous', icon: 'Package' },
] as const;

export const CATEGORY_UUID_MAP: Record<string, string> = {
  'electronics': '00000000-0000-0000-0000-000000000001',
  'bags-luggage': '00000000-0000-0000-0000-000000000002',
  'wallets-money': '00000000-0000-0000-0000-000000000003',
  'documents-ids': '00000000-0000-0000-0000-000000000004',
  'jewellery-watches': '00000000-0000-0000-0000-000000000005',
  'keys': '00000000-0000-0000-0000-000000000006',
  'clothing-accessories': '00000000-0000-0000-0000-000000000007',
  'books-stationery': '00000000-0000-0000-0000-000000000008',
  'vehicles-accessories': '00000000-0000-0000-0000-000000000009',
  'other': '00000000-0000-0000-0000-000000000010',
};

export const INDIAN_STATES = [
  { code: 'TS', name: 'Telangana' },
  { code: 'AP', name: 'Andhra Pradesh' },
] as const;

export const TELANGANA_DISTRICTS = [
  'Hyderabad',
  'Rangareddy',
  'Medchal-Malkajgiri',
  'Sangareddy',
  'Warangal',
  'Karimnagar',
  'Nizamabad',
  'Khammam',
  'Nalgonda',
  'Mahabubnagar',
  'Adilabad',
  'Siddipet',
  'Suryapet',
  'Mancherial',
  'Kamareddy',
  'Peddapalli',
  'Jagtial',
  'Jangaon',
  'Wanaparthy',
  'Bhadradri Kothagudem',
  'Yadadri Bhuvanagiri',
  'Medak',
  'Nagarkurnool',
  'Mulugu',
  'Narayanpet',
  'Rajanna Sircilla',
  'Vikarabad',
  'Nirmal',
  'Jayashankar Bhupalpally',
  'Jogulamba Gadwal',
  'Kumuram Bheem Asifabad',
  'Mahabubabad',
] as const;

export const AP_DISTRICTS = [
  'Visakhapatnam',
  'Vijayawada',
  'Guntur',
  'Nellore',
  'Kurnool',
  'Rajahmundry',
  'Tirupati',
  'Kakinada',
  'Kadapa',
  'Anantapur',
  'Eluru',
  'Ongole',
  'Srikakulam',
  'Vizianagaram',
  'Machilipatnam',
  'Chittoor',
  'Hindupur',
  'Proddatur',
  'Nandyal',
  'Adoni',
  'Tenali',
  'Tadepalligudem',
  'Bhimavaram',
  'Gudivada',
  'Narasaraopet',
  'Anakapalli',
  'Alluri Sitharama Raju',
  'Konaseema',
  'Bapatla',
  'Palnadu',
  'NTR',
  'Sri Sathya Sai',
  'Annamayya',
  'Sri Potti Sriramulu Nellore',
] as const;

export const REPORT_STATUSES = {
  SUBMITTED: { label: 'Submitted', color: 'bg-[#343047] text-[#DCC5A3] border border-[#A77A67]/40' },
  ACTIVE: { label: 'Active', color: 'bg-[#29443B]/80 text-[#C4E5CE] border border-[#4E8F77]/40 font-semibold' },
  RECOVERY_IN_PROGRESS: {
    label: 'Recovery in Progress',
    color: 'bg-[#E9C68A]/15 text-[#E9C68A] border border-[#E9C68A]/40 font-semibold',
  },
  RECOVERED: { label: 'Recovered', color: 'bg-[#512638] text-[#E9C68A] border border-[#E9C68A]/40 font-semibold' },
  RETURNED: { label: 'Returned', color: 'bg-[#29443B] text-[#E9C68A] border border-[#4E8F77]/40 font-semibold' },
  EXPIRED: { label: 'Expired', color: 'bg-[#2A1522] text-[#A77A67] border border-[#A77A67]/30' },
  CANCELLED: { label: 'Cancelled', color: 'bg-[#C44D41]/20 text-[#FFA095] border border-[#C44D41]/40' },
  CLOSED: { label: 'Closed', color: 'bg-[#201019] text-[#765565] border border-[#A77A67]/20' },
} as const;

export const CLAIM_STATUSES = {
  SUBMITTED: { label: 'Submitted', color: 'bg-[#343047] text-[#DCC5A3] border border-[#A77A67]/40' },
  UNDER_REVIEW: { label: 'Under Review', color: 'bg-[#E9C68A]/15 text-[#E9C68A] border border-[#E9C68A]/40 font-semibold' },
  APPROVED: { label: 'Approved', color: 'bg-[#29443B]/80 text-[#C4E5CE] border border-[#4E8F77]/40 font-semibold' },
  REJECTED: { label: 'Rejected', color: 'bg-[#C44D41]/20 text-[#FFA095] border border-[#C44D41]/40' },
  COMPLETED: { label: 'Completed', color: 'bg-[#512638] text-[#E9C68A] border border-[#E9C68A]/40 font-semibold' },
} as const;

/**
 * Resolves and normalizes the backend API base URL.
 * - In local dev (or when unset): defaults to '/api/v1' (routed via Vite dev reverse proxy).
 * - In production: fixes path typos (e.g. /ap1 -> /api), strips trailing slashes,
 *   and ensures '/api/v1' is present exactly once without duplication.
 */
export function resolveApiBaseUrl(rawUrl?: string): string {
  const url = (rawUrl || '').trim();
  if (!url) {
    return '/api/v1';
  }

  // Strip trailing slashes
  let clean = url.replace(/\/+$/, '');

  // Fix typo: replace /ap1 or /ap1/v1 with /api or /api/v1
  clean = clean.replace(/\/ap1(?=\/|$)/i, '/api');

  // Collapse any duplicate /api/v1 occurrences at the end
  clean = clean.replace(/(\/api\/v1)+$/i, '/api/v1');

  // Ensure /api/v1 suffix
  if (clean.endsWith('/api')) {
    clean = `${clean}/v1`;
  } else if (!clean.endsWith('/api/v1')) {
    clean = `${clean}/api/v1`;
  }

  return clean;
}

export const API_BASE_URL = resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL);

export function resolveImageUrl(url?: string | null): string | undefined {
  if (!url) return undefined;
  if (url.startsWith('http://') || url.startsWith('https://')) return url;
  if (API_BASE_URL.startsWith('http')) {
    try {
      const origin = new URL(API_BASE_URL).origin;
      return `${origin}${url.startsWith('/') ? '' : '/'}${url}`;
    } catch {
      return url;
    }
  }
  return url;
}

export const ITEMS_PER_PAGE = 12;

export const MAX_UPLOAD_SIZE = 5 * 1024 * 1024; // 5MB
export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
export const MAX_IMAGES_PER_REPORT = 5;
