import assert from 'node:assert/strict';
import test, { beforeEach } from 'node:test';

const memoryStorage = new Map<string, string>();
const storageStub = {
  getItem: (k: string) => (memoryStorage.has(k) ? memoryStorage.get(k)! : null),
  setItem: (k: string, v: string) => {
    memoryStorage.set(k, String(v));
  },
  removeItem: (k: string) => {
    memoryStorage.delete(k);
  },
  clear: () => {
    memoryStorage.clear();
  },
};
(globalThis as any).localStorage = storageStub;
(globalThis as any).window = { localStorage: storageStub };

const createdBlobUrls: string[] = [];
Object.defineProperty(globalThis.URL, 'createObjectURL', {
  configurable: true,
  writable: true,
  value: () => {
    const id = `blob:mock-${createdBlobUrls.length + 1}`;
    createdBlobUrls.push(id);
    return id;
  },
});
Object.defineProperty(globalThis.URL, 'revokeObjectURL', {
  configurable: true,
  writable: true,
  value: () => {},
});

const { api, MULTIPART_UPLOAD_TIMEOUT_MS } = await import('../src/services/api');
const { useAuthStore } = await import('../src/stores/authStore');
const { normalizeReporterPhone, validateReporterPhone } = await import('../src/lib/phoneValidation');
const { reportService } = await import('../src/services/report.service');
const { officerService } = await import('../src/services/officer.service');
const {
  claimService,
  MAX_EVIDENCE_FILE_BYTES,
  MAX_EVIDENCE_FILES_PER_SUBMIT,
  validateEvidenceFiles,
} = await import('../src/services/claim.service');

function makeFile(name: string, size: number, type: string): File {
  const bytes = new Uint8Array(Math.min(size, 32));
  const blob = new Blob([bytes], { type });
  const file = new File([blob], name, { type });
  if (size !== bytes.length) {
    Object.defineProperty(file, 'size', { value: size });
  }
  return file;
}

beforeEach(() => {
  memoryStorage.clear();
  createdBlobUrls.length = 0;
  useAuthStore.setState({
    user: { id: 'u-claimant', email: 'claimant@findnest.in', role: 'individual' } as any,
    token: 'jwt-claimant-token',
    refreshToken: null,
    isAuthenticated: true,
    isLoading: false,
    error: null,
  });
});

test('validateReporterPhone validates and normalizes Indian and E.164 numbers while rejecting invalid input', () => {
  assert.equal(normalizeReporterPhone('9876543210'), '+919876543210');
  assert.equal(normalizeReporterPhone('098765-43210'), '+919876543210');
  assert.equal(normalizeReporterPhone('+91 91234 56789'), '+919123456789');
  assert.equal(normalizeReporterPhone('+44 7911 123456'), '+447911123456');

  const reqEmpty = validateReporterPhone('', { required: true });
  assert.equal(reqEmpty.valid, false);
  assert.match(reqEmpty.error || '', /required/i);

  const invalid = validateReporterPhone('123-abc');
  assert.equal(invalid.valid, false);
  assert.match(invalid.error || '', /valid 10-digit Indian mobile number/i);

  const ok = validateReporterPhone('+91 98765 43210', { required: true });
  assert.equal(ok.valid, true);
  assert.equal(ok.normalized, '+919876543210');
});

test('validateEvidenceFiles allows JPG/PNG/WEBP/PDF <=5MB and rejects invalid types/oversized/>5 files', () => {
  const valid = [
    makeFile('invoice.pdf', 1024 * 120, 'application/pdf'),
    makeFile('photo.jpg', 1024 * 250, 'image/jpeg'),
  ];
  assert.equal(validateEvidenceFiles(valid), null);

  const badExt = [makeFile('payload.exe', 1024, 'application/octet-stream')];
  assert.match(validateEvidenceFiles(badExt) || '', /Unsupported proof format/i);

  const oversized = [makeFile('giant.pdf', MAX_EVIDENCE_FILE_BYTES + 1, 'application/pdf')];
  assert.match(validateEvidenceFiles(oversized) || '', /exceeds the 5 MB/i);

  const tooMany = Array.from({ length: MAX_EVIDENCE_FILES_PER_SUBMIT + 1 }, (_, i) =>
    makeFile(`f${i}.png`, 512, 'image/png')
  );
  assert.match(validateEvidenceFiles(tooMany) || '', /at most 5/i);
});

test('claimService sends multipart evidence, normalizes private proof blob URLs, and fetches authorized reporter contact', async () => {
  const requests: Array<{ method?: string; url?: string; timeout?: number; responseType?: string; isFormData: boolean }> = [];
  api.defaults.adapter = async (config) => {
    requests.push({
      method: config.method,
      url: config.url,
      timeout: config.timeout,
      responseType: config.responseType,
      isFormData: typeof FormData !== 'undefined' && config.data instanceof FormData,
    });

    if (config.url === '/claims/submit-with-evidence') {
      return {
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
        data: { id: 'claim-1', status: 'under_review', evidence: [], answers: [], is_suspicious: false, submitted_at: '2026-12-22T00:00:00Z' },
      };
    }
    if (config.url === '/claims/claim-1/evidence') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: { id: 'claim-1', status: 'under_review', evidence: [], answers: [], is_suspicious: false, submitted_at: '2026-12-22T00:00:00Z' },
      };
    }
    if (config.url === '/claims/claim-1/evidence/ev-9/file') {
      return {
        status: 200,
        statusText: 'OK',
        headers: { 'content-type': 'application/pdf' },
        config,
        data: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
      };
    }
    if (config.url === '/claims/claim-1/reporter-contact') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: { claim_id: 'claim-1', report_id: 'found-1', reporter_name: 'Karthik', reporter_phone: '+919988776655' },
      };
    }
    if (config.url === '/reports/found-1/contact') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: { report_id: 'found-1', reporter_phone: '+919988776655' },
      };
    }
    throw new Error(`Unexpected API call: ${config.url}`);
  };

  const submitted = await claimService.submitClaimWithEvidence({
    lost_report_id: 'lost-1',
    found_report_id: 'found-1',
    ownership_clues: 'Serial 12345 on bottom bezel',
    files: [makeFile('receipt.pdf', 1024, 'application/pdf')],
  });
  assert.equal(submitted.id, 'claim-1');
  assert.equal(requests[0].isFormData, true);
  assert.equal(requests[0].timeout, MULTIPART_UPLOAD_TIMEOUT_MS);

  const extra = await claimService.submitAdditionalEvidence('claim-1', {
    evidence_type: 'supporting_document',
    description: 'Metro pass invoice attached',
    files: [makeFile('invoice.png', 2048, 'image/png')],
  });
  assert.equal(extra.status, 'under_review');
  assert.equal(requests[1].url, '/claims/claim-1/evidence');

  const blobRes = await claimService.fetchPrivateEvidenceBlobUrl('/api/v1/claims/claim-1/evidence/ev-9/file');
  assert.equal(blobRes.objectUrl, 'blob:mock-1');
  assert.equal(blobRes.contentType, 'application/pdf');
  assert.equal(requests[2].url, '/claims/claim-1/evidence/ev-9/file');
  assert.equal(requests[2].responseType, 'blob');

  const contact = await claimService.getReporterContact('claim-1');
  assert.equal(contact.reporter_phone, '+919988776655');

  const reportContact = await reportService.getReportContact('found-1');
  assert.equal(reportContact.reporter_phone, '+919988776655');
});

test('reportService sends private_details on found report create/update and officerService receives both sides', async () => {
  const sentPayloads: Array<{ method?: string; url?: string; data?: any }> = [];
  api.defaults.adapter = async (config) => {
    sentPayloads.push({
      method: config.method,
      url: config.url,
      data: typeof config.data === 'string' ? JSON.parse(config.data) : config.data,
    });
    if (config.url === '/reports/' && config.method === 'post') {
      return {
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
        data: { id: 'found-2', type: 'found', private_details: config.data ? JSON.parse(config.data).private_details : null },
      };
    }
    if (config.url === '/reports/found-2' && config.method === 'patch') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: { id: 'found-2', type: 'found', private_details: JSON.parse(config.data).private_details },
      };
    }
    if (config.url === '/officer/cases' && config.method === 'get') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: [
          {
            id: 'claim-2',
            found_report: { private_details: { unique_marks: 'Engraved K.R.' } },
            lost_report: { private_details: { unique_marks: 'Scratch near clasp' } },
            answers: [{ id: 'a1', answer_text: 'Engraved K.R. inside flap' }],
            evidence: [],
          },
        ],
      };
    }
    throw new Error(`Unexpected API call: ${config.method} ${config.url}`);
  };

  const created: any = await reportService.createReport({
    type: 'found',
    category_id: 'cat-1',
    item_name: 'Leather Wallet',
    description: 'Found brown wallet near desk',
    state: 'Telangana',
    district: 'Hyderabad',
    event_date: '2026-12-22',
    private_details: { unique_marks: 'Engraved K.R.', contents_description: 'Metro card' },
  });
  assert.equal(created.private_details.unique_marks, 'Engraved K.R.');
  assert.equal(sentPayloads[0].data.private_details.contents_description, 'Metro card');

  const updated: any = await reportService.updateReport('found-2', {
    private_details: { confidential_clues: 'Blue pen mark inside pocket' },
  });
  assert.equal(updated.private_details.confidential_clues, 'Blue pen mark inside pocket');

  const cases = await officerService.getCases();
  assert.equal(cases[0].found_report.private_details.unique_marks, 'Engraved K.R.');
  assert.equal(cases[0].answers[0].answer_text, 'Engraved K.R. inside flap');
});

test('category question templates, appeals, and verification history endpoints integrate cleanly', async () => {
  const calls: Array<{ method?: string; url?: string; isFormData: boolean }> = [];
  api.defaults.adapter = async (config) => {
    calls.push({
      method: config.method,
      url: config.url,
      isFormData: typeof FormData !== 'undefined' && config.data instanceof FormData,
    });
    if (config.url === '/categories/question-templates') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: [{ key: 'electronics_serial_or_imei', category_key: 'electronics', question_text: 'Last 4 digits?', display_order: 10 }],
      };
    }
    if (config.url === '/reports/found-3/verification-questions' && config.method === 'get') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: [{ id: 'q-1', report_id: 'found-3', question_text: 'Sticker color?', display_order: 100, is_active: true }],
      };
    }
    if (config.url === '/reports/found-3/verification-questions' && config.method === 'post') {
      return {
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
        data: { id: 'q-2', report_id: 'found-3', question_text: 'Inner pocket?', display_order: 101, is_active: true },
      };
    }
    if (config.url === '/claims/claim-3/appeal' && config.method === 'post') {
      return {
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
        data: { id: 'ap-1', claim_id: 'claim-3', status: 'submitted', original_status: 'rejected', appellant_id: 'u-claimant', submitted_at: '2026-12-22T00:00:00Z' },
      };
    }
    if (config.url === '/claims/claim-3/history' && config.method === 'get') {
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: {
          items: [{ id: 'h-1', action: 'claim_submitted', label: 'Claim Submitted', actor_label: 'You', created_at: '2026-12-22T00:00:00Z' }],
          total: 1,
          page: 1,
          page_size: 20,
          total_pages: 1,
          has_next: false,
          has_prev: false,
        },
      };
    }
    throw new Error(`Unexpected API call: ${config.method} ${config.url}`);
  };

  const templates = await reportService.getQuestionTemplates({ category_slug: 'electronics' });
  assert.equal(templates[0].category_key, 'electronics');

  const questions = await reportService.getReportQuestions('found-3');
  assert.equal(questions[0].id, 'q-1');

  const added = await reportService.addReportQuestion('found-3', 'Inner pocket?', 101);
  assert.equal(added.id, 'q-2');

  const appeal = await claimService.submitAppeal('claim-3', {
    appeal_reason: 'Attaching clearer invoice showing serial number.',
    files: [makeFile('invoice.pdf', 1024, 'application/pdf')],
  });
  assert.equal(appeal.id, 'ap-1');
  assert.equal(calls.find((c) => c.url === '/claims/claim-3/appeal')?.isFormData, true);

  const history = await claimService.getClaimHistory('claim-3');
  assert.equal(history.items[0].action, 'claim_submitted');
});

test('resolveCategoryUuid resolves valid categories and throws on unknown or blank keys', () => {
  const live = [
    { id: 'uuid-elec', name: 'Electronics', slug: 'electronics' },
    { id: 'uuid-veh', name: 'Vehicles & Accessories', slug: 'vehicles-accessories' },
    { id: 'uuid-cloth', name: 'Clothing & Accessories', slug: 'clothing-accessories' },
  ];

  assert.equal(reportService.resolveCategoryUuid('vehicles-accessories', live), 'uuid-veh');
  assert.equal(reportService.resolveCategoryUuid('uuid-cloth', live), 'uuid-cloth');
  assert.equal(reportService.resolveCategoryUuid('electronics', []), '00000000-0000-0000-0000-000000000001');

  assert.throws(
    () => reportService.resolveCategoryUuid('totally-unknown-category', live),
    /Unknown item category/i
  );
  assert.throws(
    () => reportService.resolveCategoryUuid('totally-unknown-category', []),
    /Unknown item category/i
  );
  assert.throws(() => reportService.resolveCategoryUuid('', live), /Please select an item category/i);
});

test('canClaimReport allows only FOUND reports owned by a different user', async () => {
  const { canClaimReport, getIneligibleClaimReason } = await import('../src/lib/claimEligibility');

  assert.equal(canClaimReport({ type: 'found', user_id: 'u-finder' }, 'u-claimant'), true);
  assert.equal(getIneligibleClaimReason({ type: 'found', user_id: 'u-finder' }, 'u-claimant'), null);

  // FOUND report + report owner = unavailable
  assert.equal(canClaimReport({ type: 'found', user_id: 'u-claimant' }, 'u-claimant'), false);
  assert.match(getIneligibleClaimReason({ type: 'found', user_id: 'u-claimant' }, 'u-claimant') || '', /cannot claim a report that you created/i);

  // LOST report + any user = unavailable
  assert.equal(canClaimReport({ type: 'lost', user_id: 'u-other' }, 'u-claimant'), false);
  assert.equal(canClaimReport({ type: 'lost', user_id: 'u-claimant' }, 'u-claimant'), false);
  assert.match(getIneligibleClaimReason({ type: 'lost', user_id: 'u-other' }, 'u-claimant') || '', /Only Found item reports/i);
});
