import { api } from './api';

export const walletService = {
  async getSummary() {
    const res = await api.get('/wallet/summary');
    return res.data;
  },

  async getTransactions() {
    const res = await api.get('/wallet/transactions');
    return res.data;
  },

  async getReputation() {
    const res = await api.get('/wallet/reputation');
    return res.data;
  },

  async getPayments() {
    const res = await api.get('/payments');
    return res.data;
  },

  async createPaymentOrder(amount: number, claimId?: string, reportId?: string) {
    const res = await api.post('/payments/orders', {
      amount,
      currency: 'INR',
      claim_id: claimId,
      report_id: reportId,
    });
    return res.data;
  },
};
