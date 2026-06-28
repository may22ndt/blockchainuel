import React, { useState, useEffect, useCallback } from 'react';
import { apiService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ROLE_LABELS, ETHERSCAN_BASE_URL } from '../config/contract';
import toast from 'react-hot-toast';

const ROLES = ['manufacturer', 'inspector', 'logistics', 'pharmacy'];

const EVENT_TO_ROLE = {
  NhaSanXuatAdded: 'manufacturer',
  DonViKiemDinhAdded: 'inspector',
  DonViVanChuyenAdded: 'logistics',
  NhaThuocAdded: 'pharmacy',
};

const ROLE_TO_EVENT = {
  manufacturer: 'NhaSanXuatAdded',
  inspector: 'DonViKiemDinhAdded',
  logistics: 'DonViVanChuyenAdded',
  pharmacy: 'NhaThuocAdded',
};

const ROLE_COLORS = {
  manufacturer: 'bg-blue-100 text-blue-700',
  inspector: 'bg-indigo-100 text-indigo-700',
  logistics: 'bg-yellow-100 text-yellow-700',
  pharmacy: 'bg-green-100 text-green-700',
  admin: 'bg-purple-100 text-purple-700',
};

export default function RoleManagement() {
  const { accessToken } = useAuth();
  const [tab, setTab] = useState('list');
  const [loading, setLoading] = useState(false);
  const [listLoading, setListLoading] = useState(true);
  const [registeredRoles, setRegisteredRoles] = useState([]);
  const [revokedSet, setRevokedSet] = useState(new Set());
  const [reactivatedSet, setReactivatedSet] = useState(new Set());
  const [filterRole, setFilterRole] = useState('');
  const [opResult, setOpResult] = useState(null);

  const [addForm, setAddForm] = useState({ role: '', wallet: '' });
  const [revokeForm, setRevokeForm] = useState({ role: '', id: '', reason: '' });
  const [activateForm, setActivateForm] = useState({ role: '', id: '' });

  const fetchRoles = useCallback(async () => {
    setListLoading(true);
    try {
      // Fetch all role-add events + revoke + activate events in parallel
      const [addedRes, revokedRes, activatedRes] = await Promise.allSettled([
        apiService.getBlockchainEvents({ limit: 1000 }),
        apiService.getBlockchainEvents({ event_name: 'RoleRevoked', limit: 1000 }),
        apiService.getBlockchainEvents({ event_name: 'RoleActivated', limit: 1000 }),
      ]);

      const allEvents = addedRes.status === 'fulfilled' ? (addedRes.value.data || []) : [];
      const revokedEvents = revokedRes.status === 'fulfilled' ? (revokedRes.value.data || []) : [];
      const activatedEvents = activatedRes.status === 'fulfilled' ? (activatedRes.value.data || []) : [];

      // Build revoked wallet set (wallet address)
      const revoked = new Set(revokedEvents.map(e => (e.wallet || '').toLowerCase()));
      // Build reactivated wallet set
      const reactivated = new Set(activatedEvents.map(e => (e.wallet || '').toLowerCase()));
      setRevokedSet(revoked);
      setReactivatedSet(reactivated);

      // Filter only role-add events
      const roleAddEvents = allEvents.filter(e => EVENT_TO_ROLE[e.event_name]);
      setRegisteredRoles(roleAddEvents);
    } catch {
      setRegisteredRoles([]);
    } finally {
      setListLoading(false);
    }
  }, []);

  useEffect(() => { fetchRoles(); }, [fetchRoles]);

  const isRevoked = (wallet) => {
    const addr = (wallet || '').toLowerCase();
    return revokedSet.has(addr) && !reactivatedSet.has(addr);
  };

  const handleAdd = async (e) => {
    e.preventDefault();
    setLoading(true); setOpResult(null);
    try {
      const res = await apiService.addRole({ role: addForm.role, wallet: addForm.wallet }, accessToken);
      setOpResult({ type: 'success', data: res.data });
      toast.success('Đã thêm role thành công!');
      setAddForm({ role: '', wallet: '' });
      fetchRoles();
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi thêm role';
      toast.error(msg);
      setOpResult({ type: 'error', msg });
    } finally { setLoading(false); }
  };

  const handleRevoke = async (e) => {
    e.preventDefault();
    setLoading(true); setOpResult(null);
    try {
      const payload = { role: revokeForm.role, id: parseInt(revokeForm.id) };
      if (revokeForm.reason) payload.reason = revokeForm.reason;
      const res = await apiService.revokeRole(payload, accessToken);
      setOpResult({ type: 'success', data: res.data });
      toast.success('Đã thu hồi role!');
      setRevokeForm({ role: '', id: '', reason: '' });
      fetchRoles();
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi thu hồi role';
      toast.error(msg);
      setOpResult({ type: 'error', msg });
    } finally { setLoading(false); }
  };

  const handleActivate = async (e) => {
    e.preventDefault();
    setLoading(true); setOpResult(null);
    try {
      const res = await apiService.activateRole(
        { role: activateForm.role, id: parseInt(activateForm.id) },
        accessToken
      );
      setOpResult({ type: 'success', data: res.data });
      toast.success('Đã kích hoạt lại role!');
      setActivateForm({ role: '', id: '' });
      fetchRoles();
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi kích hoạt role';
      toast.error(msg);
      setOpResult({ type: 'error', msg });
    } finally { setLoading(false); }
  };

  // Quick action from list: pre-fill revoke/activate form
  const prefillRevoke = (ev) => {
    const role = EVENT_TO_ROLE[ev.event_name];
    setRevokeForm({ role, id: String(ev.role_id || ev.id || ''), reason: '' });
    setTab('revoke');
    setOpResult(null);
  };

  const prefillActivate = (ev) => {
    const role = EVENT_TO_ROLE[ev.event_name];
    setActivateForm({ role, id: String(ev.role_id || ev.id || '') });
    setTab('activate');
    setOpResult(null);
  };

  const filteredRoles = filterRole
    ? registeredRoles.filter(e => EVENT_TO_ROLE[e.event_name] === filterRole)
    : registeredRoles;

  const TabBtn = ({ id, label }) => (
    <button
      onClick={() => { setTab(id); setOpResult(null); }}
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
      <select value={value} onChange={onChange} required
        className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
        <option value="">Chọn role</option>
        {ROLES.map(r => (
          <option key={r} value={r}>{ROLE_LABELS[r]} ({r})</option>
        ))}
      </select>
    </div>
  );

  const OpResult = () => opResult && (
    <div className={`mt-4 rounded-lg p-4 ${opResult.type === 'success'
      ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
      {opResult.type === 'success' ? (
        <div>
          <p className="text-sm font-medium text-green-800 mb-1">✓ Giao dịch thành công</p>
          {opResult.data?.tx_hash && (
            <a href={`${ETHERSCAN_BASE_URL}/tx/${opResult.data.tx_hash}`} target="_blank" rel="noreferrer"
              className="text-xs font-mono text-green-700 hover:underline break-all">
              TX: {opResult.data.tx_hash}
            </a>
          )}
          {opResult.data?.block_number && (
            <p className="text-xs text-green-600 mt-0.5">Block: #{opResult.data.block_number}</p>
          )}
        </div>
      ) : (
        <p className="text-sm text-red-700">{opResult.msg}</p>
      )}
    </div>
  );

  return (
    <div className="max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Quản lý Role Blockchain</h1>
        <p className="text-sm text-gray-500 mt-1">
          Thêm/thu hồi/kích hoạt role trực tiếp trên smart contract
        </p>
      </div>

      <div className="flex flex-wrap gap-2 mb-6">
        <TabBtn id="list" label="📋 Danh sách role" />
        <TabBtn id="add" label="➕ Thêm role" />
        <TabBtn id="revoke" label="🚫 Thu hồi role" />
        <TabBtn id="activate" label="✅ Kích hoạt lại" />
      </div>

      {/* ===== DANH SÁCH ===== */}
      {tab === 'list' && (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <div className="p-4 border-b border-gray-100 flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-gray-700">
                {listLoading ? 'Đang tải...' : `${filteredRoles.length} role`}
              </span>
              <button onClick={fetchRoles}
                className="text-xs text-blue-500 hover:underline">↻ Refresh</button>
            </div>
            <select
              value={filterRole}
              onChange={e => setFilterRole(e.target.value)}
              className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Tất cả role</option>
              {ROLES.map(r => (
                <option key={r} value={r}>{ROLE_LABELS[r]}</option>
              ))}
            </select>
          </div>

          {listLoading ? (
            <div className="flex justify-center py-12">
              <div className="w-8 h-8 border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
            </div>
          ) : filteredRoles.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <p className="text-3xl mb-2">👤</p>
              <p className="text-sm">
                {registeredRoles.length === 0
                  ? 'Chưa có dữ liệu role — cần bật blockchain và sync events'
                  : 'Không có role nào cho bộ lọc này'}
              </p>
              {registeredRoles.length === 0 && (
                <p className="text-xs text-gray-300 mt-1">
                  BLOCKCHAIN_ENABLED=False hoặc chưa chạy sync_blockchain_events
                </p>
              )}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-100 text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Role</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Địa chỉ ví</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">ID</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Trạng thái</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filteredRoles.map((ev, i) => {
                    const role = EVENT_TO_ROLE[ev.event_name];
                    const wallet = ev.wallet || ev.updated_by || '';
                    const revoked = isRevoked(wallet);
                    return (
                      <tr key={ev._id || i} className="hover:bg-gray-50 transition-colors">
                        <td className="px-4 py-3">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${ROLE_COLORS[role]}`}>
                            {ROLE_LABELS[role] || role}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <a
                            href={`${ETHERSCAN_BASE_URL}/address/${wallet}`}
                            target="_blank" rel="noreferrer"
                            className="font-mono text-xs text-blue-600 hover:underline"
                          >
                            {wallet.slice(0, 10)}...{wallet.slice(-8)}
                          </a>
                          <button
                            onClick={() => { navigator.clipboard.writeText(wallet); toast.success('Đã copy!'); }}
                            className="ml-2 text-gray-300 hover:text-gray-500 text-xs"
                            title="Copy địa chỉ"
                          >⎘</button>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-gray-500">
                          #{ev.role_id || ev.id || '—'}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                            revoked ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'
                          }`}>
                            {revoked ? '🚫 Thu hồi' : '✅ Hoạt động'}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex gap-2">
                            {!revoked ? (
                              <button
                                onClick={() => prefillRevoke(ev)}
                                className="text-xs text-red-500 hover:text-red-700 hover:underline"
                              >
                                Thu hồi
                              </button>
                            ) : (
                              <button
                                onClick={() => prefillActivate(ev)}
                                className="text-xs text-green-600 hover:text-green-800 hover:underline"
                              >
                                Kích hoạt lại
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ===== THÊM ROLE ===== */}
      {tab === 'add' && (
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-base font-semibold text-gray-800 mb-4">Thêm ví vào role</h2>
          <form onSubmit={handleAdd} className="space-y-4">
            <RoleSelect value={addForm.role} onChange={e => setAddForm(f => ({ ...f, role: e.target.value }))} />
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Địa chỉ ví <span className="text-red-500">*</span>
              </label>
              <input
                value={addForm.wallet}
                onChange={e => setAddForm(f => ({ ...f, wallet: e.target.value }))}
                placeholder="0x..."
                required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div className="bg-yellow-50 rounded-lg p-3 text-xs text-yellow-700">
              Giao dịch gửi trực tiếp lên Sepolia bằng admin key. Ví chưa được đăng ký role nào.
            </div>
            <button type="submit" disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors">
              {loading ? 'Đang gửi giao dịch...' : 'Thêm role'}
            </button>
          </form>
          <OpResult />
        </div>
      )}

      {/* ===== THU HỒI ===== */}
      {tab === 'revoke' && (
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-base font-semibold text-gray-800 mb-4">Thu hồi role</h2>
          {revokeForm.role && revokeForm.id && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-4 text-sm text-blue-700">
              Đã chọn từ danh sách: <strong>{ROLE_LABELS[revokeForm.role]}</strong> — ID #{revokeForm.id}
            </div>
          )}
          <form onSubmit={handleRevoke} className="space-y-4">
            <RoleSelect value={revokeForm.role} onChange={e => setRevokeForm(f => ({ ...f, role: e.target.value }))} />
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Role ID on-chain <span className="text-red-500">*</span>
              </label>
              <input
                type="number" min="1"
                value={revokeForm.id}
                onChange={e => setRevokeForm(f => ({ ...f, id: e.target.value }))}
                placeholder="VD: 1"
                required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-xs text-gray-400 mt-0.5">Xem ID trong tab "Danh sách role"</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Lý do thu hồi <span className="text-gray-400">(ít nhất 5 ký tự)</span>
              </label>
              <input
                value={revokeForm.reason}
                onChange={e => setRevokeForm(f => ({ ...f, reason: e.target.value }))}
                placeholder="Lý do thu hồi role..."
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <button type="submit" disabled={loading}
              className="w-full bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors">
              {loading ? 'Đang gửi giao dịch...' : 'Thu hồi role'}
            </button>
          </form>
          <OpResult />
        </div>
      )}

      {/* ===== KÍCH HOẠT LẠI ===== */}
      {tab === 'activate' && (
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-base font-semibold text-gray-800 mb-4">Kích hoạt lại role</h2>
          {activateForm.role && activateForm.id && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-4 text-sm text-blue-700">
              Đã chọn từ danh sách: <strong>{ROLE_LABELS[activateForm.role]}</strong> — ID #{activateForm.id}
            </div>
          )}
          <form onSubmit={handleActivate} className="space-y-4">
            <RoleSelect value={activateForm.role} onChange={e => setActivateForm(f => ({ ...f, role: e.target.value }))} />
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Role ID on-chain <span className="text-red-500">*</span>
              </label>
              <input
                type="number" min="1"
                value={activateForm.id}
                onChange={e => setActivateForm(f => ({ ...f, id: e.target.value }))}
                placeholder="VD: 1"
                required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <button type="submit" disabled={loading}
              className="w-full bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors">
              {loading ? 'Đang gửi giao dịch...' : 'Kích hoạt lại'}
            </button>
          </form>
          <OpResult />
        </div>
      )}
    </div>
  );
}
