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

const { api, MULTIPART_UPLOAD_TIMEOUT_MS } = await import('../src/services/api');
const { PhotoUploadPartialError, reportService } = await import('../src/services/report.service');
const { useAuthStore } = await import('../src/stores/authStore');
const { validateImageFiles } = await import('../src/lib/imageValidation');
const { MAX_IMAGES_PER_REPORT, MAX_UPLOAD_SIZE, resolveImageUrl } = await import('../src/lib/constants');

function makeFile(name: string, size: number, type: string): File {
  const bytes = new Uint8Array(Math.min(size, 64));
  const blob = new Blob([bytes], { type });
  const file = new File([blob], name, { type });
  if (size !== bytes.length) {
    Object.defineProperty(file, 'size', { value: size });
  }
  return file;
}

beforeEach(() => {
  memoryStorage.clear();
  useAuthStore.setState({
    user: { id: 'u1', email: 'test@findnest.in', role: 'individual' } as any,
    token: 'jwt-token-123',
    refreshToken: null,
    isAuthenticated: true,
    isLoading: false,
    error: null,
  });
});

test('validateImageFiles supports single and multiple valid JPG/PNG/WEBP images up to 5', () => {
  const f1 = makeFile('wallet.jpg', 1024 * 200, 'image/jpeg');
  const resSingle = validateImageFiles([], [f1]);
  assert.equal(resSingle.error, null);
  assert.equal(resSingle.validFiles.length, 1);

  const f2 = makeFile('tag.png', 1024 * 500, 'image/png');
  const f3 = makeFile('side.webp', 1024 * 300, 'image/webp');
  const f4 = makeFile('fallback_ext.jpeg', 1024 * 100, '');
  const f5 = makeFile('back.jpg', 1024 * 150, 'image/jpg');
  const resMulti = validateImageFiles([f1], [f2, f3, f4, f5]);
  assert.equal(resMulti.error, null);
  assert.equal(resMulti.validFiles.length, 4);
});

test('validateImageFiles rejects invalid format, empty file, oversized file (>5MB), and >5 images', () => {
  const badType = makeFile('doc.pdf', 1024, 'application/pdf');
  assert.match(validateImageFiles([], [badType]).error || '', /not an accepted format/i);

  const svgFile = makeFile('icon.svg', 1024, 'image/svg+xml');
  assert.match(validateImageFiles([], [svgFile]).error || '', /not an accepted format/i);

  const emptyFile = makeFile('empty.jpg', 0, 'image/jpeg');
  assert.match(validateImageFiles([], [emptyFile]).error || '', /empty/i);

  const bigFile = makeFile('huge.jpg', MAX_UPLOAD_SIZE + 1, 'image/jpeg');
  assert.match(validateImageFiles([], [bigFile]).error || '', /exceeds the 5MB/i);

  const existing = Array.from({ length: MAX_IMAGES_PER_REPORT }, (_, i) =>
    makeFile(`p${i}.jpg`, 1024, 'image/jpeg')
  );
  const extra = makeFile('p6.jpg', 1024, 'image/jpeg');
  assert.match(validateImageFiles(existing, [extra]).error || '', /maximum of 5 images/i);
});

test('createReport without photos submits only POST /reports/', async () => {
  const calls: Array<{ method?: string; url?: string }> = [];
  api.defaults.adapter = async (config) => {
    calls.push({ method: config.method, url: config.url });
    return {
      data: { id: 'rep-1', item_name: 'Keys', photographs: [] },
      status: 201,
      statusText: 'Created',
      headers: {},
      config,
    };
  };

  const res = await reportService.createReport({ type: 'lost', item_name: 'Keys' }, []);
  assert.equal(res.id, 'rep-1');
  assert.deepEqual(calls, [{ method: 'post', url: '/reports/' }]);
});

test('createReport with multiple photos uploads to /reports/{id}/photos using FormData and multipart timeout', async () => {
  const calls: Array<{
    method?: string;
    url?: string;
    isFormData: boolean;
    fileCount: number;
    timeout?: number;
    contentType?: unknown;
    auth?: unknown;
  }> = [];

  api.defaults.adapter = async (config) => {
    const isFormData = config.data instanceof FormData;
    const fileCount = isFormData ? (config.data as FormData).getAll('files').length : 0;
    const contentType =
      typeof (config.headers as any)?.get === 'function'
        ? (config.headers as any).get('Content-Type')
        : (config.headers as any)?.['Content-Type'];
    const auth =
      typeof (config.headers as any)?.get === 'function'
        ? (config.headers as any).get('Authorization')
        : (config.headers as any)?.Authorization;

    calls.push({
      method: config.method,
      url: config.url,
      isFormData,
      fileCount,
      timeout: config.timeout,
      contentType,
      auth,
    });

    if (config.url === '/reports/') {
      return {
        data: { id: 'rep-2', item_name: 'Backpack', photographs: [] },
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
      };
    }

    return {
      data: {
        id: 'rep-2',
        item_name: 'Backpack',
        photographs: [
          {
            id: 'ph-1',
            file_path: 'reports/rep-2/p1.jpg',
            file_url: 'https://res.cloudinary.com/demo/image/upload/p1.jpg',
            thumbnail_url: 'https://res.cloudinary.com/demo/image/upload/t_p1.jpg',
            order: 0,
            is_primary: true,
          },
          {
            id: 'ph-2',
            file_path: 'reports/rep-2/p2.png',
            file_url: 'https://res.cloudinary.com/demo/image/upload/p2.png',
            thumbnail_url: null,
            order: 1,
            is_primary: false,
          },
        ],
      },
      status: 201,
      statusText: 'Created',
      headers: {},
      config,
    };
  };

  const f1 = makeFile('p1.jpg', 2048, 'image/jpeg');
  const f2 = makeFile('p2.png', 4096, 'image/png');
  const result = await reportService.createReport({ type: 'found', item_name: 'Backpack' }, [f1, f2]);

  assert.equal(calls.length, 2);
  assert.equal(calls[0].url, '/reports/');
  assert.equal(calls[1].url, '/reports/rep-2/photos');
  assert.equal(calls[1].isFormData, true);
  assert.equal(calls[1].fileCount, 2);
  assert.equal(calls[1].timeout, MULTIPART_UPLOAD_TIMEOUT_MS);
  assert.notEqual(calls[1].contentType, 'application/json');
  assert.equal(calls[1].auth, 'Bearer jwt-token-123');
  assert.equal(result.photographs?.length, 2);
  assert.equal(
    resolveImageUrl(result.photographs?.[0].thumbnail_url || result.photographs?.[0].file_url),
    'https://res.cloudinary.com/demo/image/upload/t_p1.jpg'
  );
  assert.equal(
    resolveImageUrl('/api/v1/reports/photos/ph-2/file'),
    '/api/v1/reports/photos/ph-2/file'
  );
});

test('partial upload failure preserves created report and retry uploads photos without duplicating report', async () => {
  const calls: string[] = [];
  let failPhotoUpload = true;

  api.defaults.adapter = async (config) => {
    calls.push(`${config.method?.toUpperCase()} ${config.url}`);
    if (config.url === '/reports/') {
      return {
        data: { id: 'rep-saved-1', item_name: 'Camera', photographs: [] },
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
      };
    }
    if (failPhotoUpload) {
      const err: any = new Error('Server Upload Error');
      err.config = config;
      err.response = { status: 500, data: { detail: 'Cloudinary timeout' }, headers: {}, config };
      err.isAxiosError = true;
      throw err;
    }
    return {
      data: {
        id: 'rep-saved-1',
        photographs: [
          {
            id: 'ph-retry-1',
            file_path: 'p.jpg',
            file_url: 'https://res.cloudinary.com/demo/image/upload/retry.jpg',
            order: 0,
            is_primary: true,
          },
        ],
      },
      status: 201,
      statusText: 'Created',
      headers: {},
      config,
    };
  };

  const photo = makeFile('cam.jpg', 2048, 'image/jpeg');
  let savedId = '';
  try {
    await reportService.createReport({ type: 'lost', item_name: 'Camera' }, [photo]);
    assert.fail('Expected PhotoUploadPartialError');
  } catch (err: any) {
    assert.ok(err instanceof PhotoUploadPartialError);
    assert.equal(err.report.id, 'rep-saved-1');
    assert.match(err.message, /Cloudinary timeout/);
    savedId = err.report.id;
  }

  // Retry uses uploadReportPhotos with savedId directly -> never calls POST /reports/ again
  failPhotoUpload = false;
  const retried = await reportService.uploadReportPhotos(savedId, [photo]);
  assert.equal(retried.photographs?.length, 1);
  assert.deepEqual(calls, [
    'POST /reports/',
    'POST /reports/rep-saved-1/photos',
    'POST /reports/rep-saved-1/photos',
  ]);
});

test('authentication failure (401) during photo upload surfaces clear auth error and preserves saved report', async () => {
  api.defaults.adapter = async (config) => {
    if (config.url === '/reports/') {
      return {
        data: { id: 'rep-auth-1', photographs: [] },
        status: 201,
        statusText: 'Created',
        headers: {},
        config,
      };
    }
    const err: any = new Error('Unauthorized');
    err.config = config;
    err.response = { status: 401, data: { detail: 'Could not validate credentials' }, headers: {}, config };
    err.isAxiosError = true;
    throw err;
  };

  const photo = makeFile('watch.jpg', 2048, 'image/jpeg');
  await assert.rejects(
    () => reportService.createReport({ type: 'lost', item_name: 'Watch' }, [photo]),
    (err: any) =>
      err instanceof PhotoUploadPartialError &&
      err.report.id === 'rep-auth-1' &&
      /Authentication session expired/i.test(err.message)
  );
});

test('deleteReportPhoto invokes DELETE /reports/{reportId}/photos/{photoId}', async () => {
  const calls: string[] = [];
  api.defaults.adapter = async (config) => {
    calls.push(`${config.method?.toUpperCase()} ${config.url}`);
    return {
      data: { id: 'rep-del-1', photographs: [] },
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
    };
  };

  const updated = await reportService.deleteReportPhoto('rep-del-1', 'ph-99');
  assert.deepEqual(calls, ['DELETE /reports/rep-del-1/photos/ph-99']);
  assert.equal(updated.photographs?.length, 0);
});
