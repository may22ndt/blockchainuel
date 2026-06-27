import React, { useState } from 'react';
import { apiService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ROLE_LABELS } from '../config/contract';
import toast from 'react-hot-toast';

const ROLES = ['manufacturer', 'inspector', 'logistics', 'pharmacy'];

export default function RoleManagement() {
  const { accessToken } = useAuth();
  const [tab, setTab] = useState('add');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const [addForm, setAddForm] = useState({ role: '', wallet: '' });
  const [revokeForm, setRevokeForm] = useState({ role: '', id: '', reason: '' });
  const [activateForm, setActivateForm] = useState({ role: '', id: '' });

  const handleAdd = async (e) => {
    e.preventDefault();
    if (!addForm.role || !addForm.wallet) return;
    setLoading(true);
    setResult(null);
    try {
      const res = await apiService.addRole({ role: addForm.role, wallet: addForm.wallet }, accessToken);
      setResult({ type: 'success', data: res.data });
      toast.success('Đã thêm role thành công!');
      setAddForm({ role: '', wallet: '' });
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi thêm role';
      toast.error(msg);
      setResult({ type: 'error', msg });
    } finally {
      setLoading(false);
    }
  };

  const handleRevoke = async (e) => {
    e.preventDefault();
    if (!revokeForm.role || !revokeForm.id) return;
    setLoading(true);
    setResult(null);
    try {
      const payload = { role: revokeForm.role, id: parseInt(revokeForm.id) };
      if (revokeForm.reason) payload.reason = revokeForm.reason;
      const res = await apiService.revokeRole(payload, accessToken);
      setResult({ type: 'success', data: res.data });
      toast.success('Đã thu hồi role!');
      setRevokeForm({ role: '', id: '', reason: '' });
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi thu hồi role';
      toast.error(msg);
      setResult({ type: 'error', msg });
    } finally {
      setLoading(false);
    }
  };

  const handleActivate = async (e) => {
    e.preventDefault();
    if (!activateForm.role || !activateForm.id) return;
    setLoading(true);
    setResult(null);
    try {
      const res = await apiService.activateRole(
        { role: activateForm.role, id: parseInt(activateForm.id) },
        accessToken
      );
      setResult({ type: 'success', data: res.data });
      toast.success('Đã kích hoạt lại role!');
      setActivateForm({ role: '', id: '' });
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi kích hoạt role';
      toast.error(msg);
      setResult({ type: 'error', msg });
    } finally {
      setLoading(false);
    }
  };

  const TabBtn = ({ id, label }) => (
    <button
      onClick={() => { setTab(id); setResult(null); }}
      className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
        tab === id ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
      }`}
    >
      {label}
    </button>
  );

  const RoleSelect = ({ value, onChange }) => (
    <div>
      <label className="block text-sm font-medium text-gray-700 mb-1">
        Role <span className="text-red-500">*</span>
      </label>
      <select
        value={value}
        onChange={onChange}
        required
        className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        <option value="">Chọn role</option>
        {ROLES.map((r) => (
          <option key={r} value={r}>{ROLE_LABELS[r]} ({r})</option>
        ))}
      </select>
    </div>
  );

  return (
    <div className="max-w-xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Quản lý Role Blockchain</h1>
      <p className="text-sm text-gray-500 mb-6">
        Thêm/thu hồi/kích hoạt role trực tiếp trên smart contract (yêu cầu admin key có gas ETH trên Sepolia)
      </p>

      <div className="flex gap-2 mb-6">
        <TabBtn id="add" label="➕ Thêm role" />
        <TabBtn id="revoke" label="🚫 Thu hồi role" />
        <TabBtn id="activate" label="✅ Kích hoạt lại" />
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        {tab === 'add' && (
          <form onSubmit={handleAdd} className="space-y-4">
            <h2 className="text-base font-semibold text-gray-800">Thêm ví vào role</h2>
            <RoleSelect value={addForm.role} onChange={(e) => setAddForm((f) => ({ ...f, role: e.target.value }))} />
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Địa chỉ ví <span className="text-red-500">*</span>
              </label>
              <input
                value={addForm.wallet}
                onChange={(e) => setAddForm((f) => ({ ...f, wallet: e.target.value }))}
                placeholder="0x..."
                required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div className="bg-yellow-50 rounded-lg p-3 text-xs text-yellow-700">
              Giao dịch sẽ được gửi trực tiếp lên Sepolia bằng admin key. Đảm bảo ví chưa có role trong hệ thống.
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors"
            >
              {loading ? 'Đang gửi giao dịch...' : 'Thêm role'}
            </button>
          </form>
        )}

        {tab === 'revoke' && (
          <form onSubmit={handleRevoke} className="space-y-4">
            <h2 className="text-base font-semibold text-gray-800">Thu hồi role</h2>
            <RoleSelect value={revokeForm.role} onChange={(e) => setRevokeForm((f) => ({ ...f, role: e.target.value }))} />
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Role ID on-chain <span className="text-red-500">*</span>
              </label>
              <input
                type="number"
                value={revokeForm.id}
                onChange={(e) => setRevokeForm((f) => ({ ...f, id: e.target.value }))}
                placeholder="VD: 1"
                required
                min="1"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-xs text-gray-400 mt-0.5">ID trên smart contract, không phải Django ID</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Lý do thu hồi (ít nhất 5 ký tự)
              </label>
              <input
                value={revokeForm.reason}
                onChange={(e) => setRevokeForm((f) => ({ ...f, reason: e.target.value }))}
                placeholder="Lý do thu hồi role..."
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors"
            >
              {loading ? 'Đang gửi giao dịch...' : 'Thu hồi role'}
            </button>
          </form>
        )}

        {tab === 'activate' && (
          <form onSubmit={handleActivate} className="space-y-4">
            <h2 className="text-base font-semibold text-gray-800">Kích hoạt lại role</h2>
            <RoleSelect value={activateForm.role} onChange={(e) => setActivateForm((f) => ({ ...f, role: e.target.value }))} />
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Role ID on-chain <span className="text-red-500">*</span>
              </label>
              <input
                type="number"
                value={activateForm.id}
                onChange={(e) => setActivateForm((f) => ({ ...f, id: e.target.value }))}
                placeholder="VD: 1"
                required
                min="1"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors"
            >
              {loading ? 'Đang gửi giao dịch...' : 'Kích hoạt lại'}
            </button>
          </form>
        )}

        {/* Result */}
        {result && (
          <div className={`mt-4 rounded-lg p-4 ${result.type === 'success' ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
            {result.type === 'success' ? (
              <div>
                <p className="text-sm font-medium text-green-800 mb-2">✓ Giao dịch thành công</p>
                {result.data?.tx_hash && (
                  <p className="text-xs font-mono text-green-700 break-all">TX: {result.data.tx_hash}</p>
                )}
                {result.data?.block_number && (
                  <p className="text-xs text-green-600">Block: #{result.data.block_number}</p>
                )}
              </div>
            ) : (
              <p className="text-sm text-red-700">{result.msg}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
