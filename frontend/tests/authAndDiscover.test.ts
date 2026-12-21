import assert from 'node:assert/strict';
import test, { beforeEach } from 'node:test';
import axios from 'axios';

// Provide minimal browser globals required by Zustand persist middleware before importing stores/services.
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

const { api } = await import('../src/services/api');
const { authService } = await import('../src/services/auth.service');
const { useAuthStore } = await import('../src/stores/authStore');
const { resolveDiscoverCategoryFilter } = await import('../src/lib/categoryFilter');

const sampleUser = {
  id: 'user-1',
  email: 'user@findnest.in',
  first_name: 'Test',
  last_name: 'User',
  role: 'individual' as const,
};

function setAuthenticatedState(token: string, refreshToken: string) {
  useAuthStore.setState({
    user: sampleUser as any,
    token,
    refreshToken,
    isAuthenticated: true,
    isLoading: false,
    error: null,
  });
}

beforeEach(() => {
  memoryStorage.clear();
  useAuthStore.setState({
    user: null,
    token: null,
    refreshToken: null,
    isAuthenticated: false,
    isLoading: false,
    error: null,
  });
});

test('explicit logout captures token, clears store first, and sends Bearer token to /auth/logout', async () => {
  const requests: Array<{ url?: string; method?: string; authHeader?: unknown; tokenAtSendTime: string | null }> = [];
  const adapter = async (config: any) => {
    const authHeader =
      typeof config.headers?.get === 'function'
        ? config.headers.get('Authorization')
        : config.headers?.Authorization;
    requests.push({
      url: config.url,
      method: config.method,
      authHeader,
      tokenAtSendTime: useAuthStore.getState().token,
    });
    return {
      data: { message: 'ok' },
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
    };
  };
  api.defaults.adapter = adapter;

  setAuthenticatedState('captured-jwt-token', 'refresh-token-1');
  useAuthStore.getState().logout();

  assert.equal(useAuthStore.getState().token, null);
  assert.equal(useAuthStore.getState().refreshToken, null);
  assert.equal(useAuthStore.getState().user, null);
  assert.equal(useAuthStore.getState().isAuthenticated, false);

  await new Promise((r) => setTimeout(r, 20));

  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, '/auth/logout');
  assert.equal(requests[0].method, 'post');
  assert.equal(requests[0].authHeader, 'Bearer captured-jwt-token');
  assert.equal(requests[0].tokenAtSendTime, null);
});

test('explicit logout keeps local auth cleared even if /auth/logout fails', async () => {
  let called = 0;
  api.defaults.adapter = async (config) => {
    called += 1;
    const err: any = new Error('Network down');
    err.config = config;
    err.response = { status: 500, data: {}, headers: {}, config };
    err.isAxiosError = true;
    throw err;
  };

  setAuthenticatedState('token-fail-remote', 'refresh-2');
  useAuthStore.getState().logout();
  await new Promise((r) => setTimeout(r, 20));

  assert.equal(called, 1);
  assert.equal(useAuthStore.getState().token, null);
  assert.equal(useAuthStore.getState().isAuthenticated, false);
});

test('React onClick event passed to logout still performs remote logout safely', async () => {
  let capturedAuthHeader: unknown = null;
  api.defaults.adapter = async (config) => {
    capturedAuthHeader =
      typeof (config.headers as any)?.get === 'function'
        ? (config.headers as any).get('Authorization')
        : (config.headers as any)?.Authorization;
    return { data: {}, status: 200, statusText: 'OK', headers: {}, config };
  };

  setAuthenticatedState('click-token', 'refresh-click');
  const syntheticClickEvent = { type: 'click', preventDefault: () => {} };
  (useAuthStore.getState().logout as any)(syntheticClickEvent);
  await new Promise((r) => setTimeout(r, 20));

  assert.equal(capturedAuthHeader, 'Bearer click-token');
  assert.equal(useAuthStore.getState().isAuthenticated, false);
});

test('401 response interceptor cleans local state without triggering another /auth/logout request', async () => {
  const urls: string[] = [];
  const adapter = async (config: any) => {
    urls.push(String(config.url || ''));
    const err: any = new Error('Unauthorized');
    err.config = config;
    err.response = { status: 401, data: { detail: 'Expired' }, headers: {}, config };
    err.isAxiosError = true;
    throw err;
  };
  api.defaults.adapter = adapter;
  axios.defaults.adapter = adapter;

  setAuthenticatedState('expired-token', 'expired-refresh');

  await assert.rejects(() => api.get('/reports/my'));
  await new Promise((r) => setTimeout(r, 20));

  // Only /reports/my and one /auth/refresh attempt should happen; NEVER /auth/logout
  assert.deepEqual(urls, ['/reports/my', '/api/v1/auth/refresh']);
  assert.equal(useAuthStore.getState().token, null);
  assert.equal(useAuthStore.getState().isAuthenticated, false);
});

test('/auth/logout returning 401 does not trigger refresh or recursive logout calls', async () => {
  const urls: string[] = [];
  const adapter = async (config: any) => {
    urls.push(String(config.url || ''));
    const err: any = new Error('Unauthorized');
    err.config = config;
    err.response = { status: 401, data: { detail: 'Invalid token' }, headers: {}, config };
    err.isAxiosError = true;
    throw err;
  };
  api.defaults.adapter = adapter;
  axios.defaults.adapter = adapter;

  setAuthenticatedState('stale-token', 'valid-refresh');
  await assert.rejects(() => authService.logout('stale-token'));
  await new Promise((r) => setTimeout(r, 20));

  assert.deepEqual(urls, ['/auth/logout']);
});

test('initialize() failure clears invalid local auth without sending a remote /auth/logout request', async () => {
  const urls: string[] = [];
  api.defaults.adapter = async (config) => {
    urls.push(String(config.url || ''));
    const err: any = new Error('Server error');
    err.config = config;
    err.response = { status: 500, data: { detail: 'Transient backend failure' }, headers: {}, config };
    err.isAxiosError = true;
    throw err;
  };

  setAuthenticatedState('init-token', 'init-refresh');
  await useAuthStore.getState().initialize();
  await new Promise((r) => setTimeout(r, 20));

  assert.deepEqual(urls, ['/users/me']);
  assert.equal(useAuthStore.getState().token, null);
  assert.equal(useAuthStore.getState().isAuthenticated, false);
  assert.equal(useAuthStore.getState().isLoading, false);
});

test('Discover category resolution preserves selection while loading and never silently omits unresolvable categories', () => {
  const liveCats = [
    { id: '30e56d1d-c7ac-4474-b5b1-9f76977bb1d2', name: 'General', slug: 'general' },
    { id: '40e56d1d-c7ac-4474-b5b1-9f76977bb1d3', name: 'Electronics', slug: 'electronics' },
  ];

  assert.deepEqual(resolveDiscoverCategoryFilter('all', [], false), {
    status: 'all',
    categoryId: undefined,
  });

  assert.deepEqual(resolveDiscoverCategoryFilter('electronics', [], false), {
    status: 'waiting',
  });

  assert.deepEqual(resolveDiscoverCategoryFilter('electronics', liveCats, true), {
    status: 'resolved',
    categoryId: '40e56d1d-c7ac-4474-b5b1-9f76977bb1d3',
  });
  assert.deepEqual(
    resolveDiscoverCategoryFilter('30e56d1d-c7ac-4474-b5b1-9f76977bb1d2', liveCats, true),
    {
      status: 'resolved',
      categoryId: '30e56d1d-c7ac-4474-b5b1-9f76977bb1d2',
    }
  );

  assert.deepEqual(resolveDiscoverCategoryFilter('nonexistent-cat', liveCats, true), {
    status: 'unresolved',
  });

  assert.deepEqual(resolveDiscoverCategoryFilter('electronics', [], true), {
    status: 'resolved',
    categoryId: '00000000-0000-0000-0000-000000000001',
  });
  assert.deepEqual(resolveDiscoverCategoryFilter('nonexistent-cat', [], true), {
    status: 'unresolved',
  });
});
