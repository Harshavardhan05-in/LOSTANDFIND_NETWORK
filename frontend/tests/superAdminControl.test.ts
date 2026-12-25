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

const { api } = await import('../src/services/api');
const { useAuthStore } = await import('../src/stores/authStore');
const { adminService, SUPPORTED_ENTITY_TYPES } = await import('../src/services/admin.service');

beforeEach(() => {
  memoryStorage.clear();
  useAuthStore.setState({
    user: { id: 'sa-1', email: 'admin@findnest.in', role: 'super_admin' } as any,
    token: 'jwt-super-admin',
    refreshToken: null,
    isAuthenticated: true,
    isLoading: false,
    error: null,
  });
});

test('SUPPORTED_ENTITY_TYPES lists all 12 manageable platform record types without audit logs', () => {
  const keys = SUPPORTED_ENTITY_TYPES.map((e) => e.value);
  assert.equal(keys.length, 12);
  assert.equal(keys.includes('lost_report' as any), true);
  assert.equal(keys.includes('verification_question' as any), true);
  assert.equal(keys.includes('claim_appeal' as any), true);
  assert.equal(keys.includes('organization' as any), true);
  assert.equal(keys.includes('audit_logs' as any), false);
});

test('adminService user lifecycle, record management, recovery, and audit methods send exact endpoints & params', async () => {
  const calls: Array<{ method?: string; url?: string; params?: any; data?: any }> = [];
  api.defaults.adapter = async (config) => {
    calls.push({
      method: config.method,
      url: config.url,
      params: config.params,
      data: typeof config.data === 'string' ? JSON.parse(config.data) : config.data,
    });
    if (config.url === '/admin/audit-logs/export') {
      return { status: 200, statusText: 'OK', headers: {}, config, data: 'id,action\n1,DELETE\n' };
    }
    if (config.url === '/admin/audit-logs/verify') {
      return { status: 200, statusText: 'OK', headers: {}, config, data: { valid: true, checked_entries: 5, verified_entries: 5, broken_at_id: null, reason: 'OK' } };
    }
    return {
      status: 200,
      statusText: 'OK',
      headers: {},
      config,
      data: { ok: true, items: [], total: 0, page: 1, page_size: 20, total_pages: 0, has_next: false, has_prev: false },
    };
  };

  await adminService.searchUsers({ search: 'priya', status: 'suspended', page: 2, page_size: 10 });
  await adminService.getUserDetails('u-1');
  await adminService.suspendUser('u-1', 'Fraudulent claims');
  await adminService.unsuspendUser('u-1', 'Verified identity');
  await adminService.deleteUser('u-1', { reason: 'Permanent purge test', permanent: true, confirm_super_admin_delete: false });
  await adminService.listRecords('claim_appeal', { search: 'proof', page: 1 });
  await adminService.deleteRecord('claim_appeal', 'ap-1', { reason: 'Duplicate appeal', permanent: false });
  await adminService.bulkDeleteRecords('notification', { record_ids: ['n-1', 'n-2'], reason: 'Spam cleanup', confirm: true });
  await adminService.listDeletedRecords({ entity_type: 'notification', include_restored: true });
  await adminService.restoreDeletedRecord('del-1', 'Restored after review');
  await adminService.purgeDeletedRecord('del-1', 'Retention elapsed', true);
  await adminService.getAuditSummary();
  await adminService.searchAuditLogs({ action: 'DELETE', outcome: 'SUCCESS' });
  const verify = await adminService.verifyAuditLogs();
  const csv = await adminService.exportAuditLogsCsv({ outcome: 'FAILURE' });

  assert.equal(verify.valid, true);
  assert.equal(verify.checked_entries, 5);
  assert.match(csv, /^id,action/m);
  assert.equal(calls[0].url, '/admin/users/search');
  assert.equal(calls[0].params.status, 'suspended');
  assert.equal(calls[2].url, '/admin/users/u-1/suspend');
  assert.equal(calls[4].method, 'delete');
  assert.equal(calls[4].params.permanent, true);
  assert.equal(calls[7].url, '/admin/records/notification/bulk-delete');
  assert.equal(calls[7].data.confirm, true);
  assert.equal(calls[10].params.confirm_permanent, true);
});
