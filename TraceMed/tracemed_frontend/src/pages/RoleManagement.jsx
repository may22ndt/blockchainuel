import React, { useState, useEffect, useCallback } from 'react';
import { apiService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { ROLE_LABELS, ETHERSCAN_BASE_URL } from '../config/contract';
import toast from 'react-hot-toast';

const ROLES = ['manufacturer', 'inspector', 'logistics', 'pharmacy'];

const ROLE_COLORS = {
  manufacturer: 'bg-blue-100 text-blue-700',
  inspector:    'bg-indigo-100 text-indigo-700',
  logistics:    'bg-yellow-100 text-yellow-700',
  pharmacy:     'bg-green-100 text-green-700',
};

export default function RoleManagement() {
  const { accessToken } = useAuth();
  const [tab, setTab] = useState('list');
  const [loading, setLoading] = useState(false);
  const [listLoading, setListLoading] = useState(true);
  const [registeredRoles, setRegisteredRoles] = useState([]);
  const [filterRole, setFilterRole] = useState('');
  const [opResult, setOpResult] = useState(null);
  const [addForm, setAddForm] = useState({ role: '', wallet: '' });
  const [confirmTarget, setConfirmTarget] = useState(null);

  const fetchRoles = useCallback(async () => {
    setListLoading(true);
    try {
      const res = await apiService.listRoles(accessToken);
      setRegisteredRoles(res.data || []);
    } catch {
      setRegisteredRoles([]);
    } finally {
      setListLoading(false);
    }
  }, [accessToken]);

  useEffect(() => { fetchRoles(); }, [fetchRoles]);

  const handleAdd = async (e) => {
    e.preventDefault();
    setLoading(true); setOpResult(null);
    try {
      const res = await apiService.addRole({ role: addForm.role, wallet: addForm.wallet }, accessToken);
      setOpResult({ type: 'success', data: res.data });
      toast.success('Đã cấp role thành công!');
      setAddForm({ role: '', wallet: '' });
      fetchRoles();
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi thêm role';
      toast.error(msg);
      setOpResult({ type: 'error', msg });
    } finally { setLoading(false); }
  };

  const handleRevoke = async (doc) => {
    setLoading(true); setConfirmTarget(null);
    try {
      await apiService.revokeRole(
        { role: doc.role, wallet: doc.wallet_address || doc.wallet, id: doc.role_id },
        accessToken
      );
      toast.success('Đã thu hồi role!');
      fetchRoles();
    } catch (err) {
      toast.error(err?.response?.data?.message || 'Lỗi thu hồi role');
    } finally { setLoading(false); }
  };

  const handleActivate = async (doc) => {
    setLoading(true); setConfirmTarget(null);
    try {
      await apiService.activateRole(
        { role: doc.role, wallet: doc.wallet_address || doc.wallet, id: doc.role_id },
        accessToken
      );
      toast.success('Đã kích hoạt lại role!');
      fetchRoles();
    } catch (err) {
      toast.error(err?.response?.data?.message || 'Lỗi kích hoạt role');
    } finally { setLoading(false); }
  };

  const filteredRoles = filterRole
    ? registeredRoles.filter(r => r.role === filterRole)
    : registeredRoles;

  const TabBtn = ({ id, label }) => (
    <button
      onClick={() => { setTab(id); setOpResult(null); }}
      className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
        tab === id ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
      }`}
    >{label}</button>
  );

  return (
    <div className="max-w-4xl mx-auto">
      {/* Confirm dialog */}
      {confirmTarget && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl p-6 shadow-xl max-w-sm w-full mx-4">
            <h3 className="font-bold text-gray-900 mb-2">
              {confirmTarget.action === 'revoke' ? '🚫 Thu hồi role' : '✅ Kích hoạt lại role'}
            </h3>
            <p className="text-sm text-gray-600 mb-1">
              Role: <strong>{ROLE_LABELS[confirmTarget.doc.role]}</strong>
            </p>
            <p className="text-xs font-mono text-gray-500 break-all mb-4">
              {confirmTarget.doc.wallet_address || confirmTarget.doc.wallet}
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => confirmTarget.action === 'revoke'
                  ? handleRevoke(confirmTarget.doc)
                  : handleActivate(confirmTarget.doc)
                }
                disabled={loading}
                className={`flex-1 py-2 rounded-lg text-white font-medium text-sm disabled:opacity-50 ${
                  confirmTarget.action === 'revoke' ? 'bg-red-600 hover:bg-red-700' : 'bg-green-600 hover:bg-green-700'
                }`}
              >
                {loading ? 'Đang xử lý...' : 'Xác nhận'}
              </button>
              <button
                onClick={() => setConfirmTarget(null)}
                className="flex-1 py-2 rounded-lg border border-gray-300 text-gray-700 text-sm hover:bg-gray-50"
              >Hủy</button>
            </div>
          </div>
        </div>
      )}

      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Quản lý Role</h1>
        <p className="text-sm text-gray-500 mt-1">Cấp / Thu hồi quyền đăng nhập cho ví</p>
      </div>

      <div className="flex flex-wrap gap-2 mb-6">
        <TabBtn id="list" label="📋 Danh sách" />
        <TabBtn id="add" label="➕ Cấp role mới" />
      </div>

      {/* ===== DANH SÁCH ===== */}
      {tab === 'list' && (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <div className="p-4 border-b border-gray-100 flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-gray-700">
                {listLoading ? 'Đang tải...' : `${filteredRoles.length} role`}
              </span>
              <button onClick={fetchRoles} className="text-xs text-blue-500 hover:underline">↻ Refresh</button>
            </div>
            <select
              value={filterRole}
              onChange={e => setFilterRole(e.target.value)}
              className="border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Tất cả role</option>
              {ROLES.map(r => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
            </select>
          </div>

          {listLoading ? (
            <div className="flex justify-center py-12">
              <div className="w-8 h-8 border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
            </div>
          ) : filteredRoles.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <p className="text-3xl mb-2">👤</p>
              <p className="text-sm">Chưa có role nào được cấp</p>
              <p className="text-xs text-gray-300 mt-1">Bấm "Cấp role mới" để thêm ví</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-100 text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Role</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Địa chỉ ví</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Trạng thái</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Nguồn</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filteredRoles.map((doc, i) => {
                    const wallet = doc.wallet_address || doc.wallet || '';
                    const isActive = doc.active !== false;
                    return (
                      <tr key={doc.wallet || i} className="hover:bg-gray-50 transition-colors">
                        <td className="px-4 py-3">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${ROLE_COLORS[doc.role] || 'bg-gray-100 text-gray-600'}`}>
                            {ROLE_LABELS[doc.role] || doc.role}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-1">
                            <a
                              href={`${ETHERSCAN_BASE_URL}/address/${wallet}`}
                              target="_blank" rel="noreferrer"
                              className="font-mono text-xs text-blue-600 hover:underline"
                            >
                              {wallet.slice(0, 10)}...{wallet.slice(-8)}
                            </a>
                            <button
                              onClick={() => { navigator.clipboard.writeText(wallet); toast.success('Đã copy!'); }}
                              className="text-gray-300 hover:text-gray-500 text-xs ml-1"
                              title="Copy địa chỉ"
                            >⎘</button>
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                            isActive ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                          }`}>
                            {isActive ? '✅ Hoạt động' : '🚫 Thu hồi'}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-xs text-gray-400">
                          {(doc.source === 'db' || doc.source === 'admin_db') ? '🗄️ Database' : '⛓️ Blockchain'}
                        </td>
                        <td className="px-4 py-3">
                          {isActive ? (
                            <button
                              onClick={() => setConfirmTarget({ doc, action: 'revoke' })}
                              className="text-xs text-red-500 hover:text-red-700 hover:underline font-medium"
                            >Thu hồi</button>
                          ) : (
                            <button
                              onClick={() => setConfirmTarget({ doc, action: 'activate' })}
                              className="text-xs text-green-600 hover:text-green-800 hover:underline font-medium"
                            >Kích hoạt lại</button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <div className="p-3 bg-blue-50 border-t border-blue-100 text-xs text-blue-600">
            Ví cấu hình sẵn trong <code>.env</code> (*_WALLET_ADDRESS) không hiển thị ở đây nhưng vẫn đăng nhập được bình thường.
          </div>
        </div>
      )}

      {/* ===== CẤP ROLE MỚI ===== */}
      {tab === 'add' && (
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-base font-semibold text-gray-800 mb-4">Cấp role cho ví mới</h2>
          <form onSubmit={handleAdd} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Role <span className="text-red-500">*</span>
              </label>
              <select
                value={addForm.role}
                onChange={e => setAddForm(f => ({ ...f, role: e.target.value }))}
                required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="">Chọn role</option>
                {ROLES.map(r => <option key={r} value={r}>{ROLE_LABELS[r]} ({r})</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Địa chỉ ví Ethereum <span className="text-red-500">*</span>
              </label>
              <input
                value={addForm.wallet}
                onChange={e => setAddForm(f => ({ ...f, wallet: e.target.value }))}
                placeholder="0x..."
                required
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-xs text-gray-400 mt-0.5">Ví này sẽ có thể đăng nhập với role được chọn</p>
            </div>

            {addForm.role && (
              <div className="bg-gray-50 rounded-lg p-3 text-sm">
                <p className="font-medium text-gray-700 mb-1">Quyền của <strong>{ROLE_LABELS[addForm.role]}</strong>:</p>
                <ul className="text-xs space-y-0.5 text-gray-500 list-disc list-inside">
                  {addForm.role === 'manufacturer' && <>
                    <li>Tạo lô thuốc mới</li>
                    <li>Cập nhật: Đã sản xuất, Hủy lô</li>
                  </>}
                  {addForm.role === 'inspector' && <li>Cập nhật: Đã kiểm định</li>}
                  {addForm.role === 'logistics' && <li>Cập nhật: Đang vận chuyển</li>}
                  {addForm.role === 'pharmacy' && <li>Cập nhật: Đã nhận, Đã bán, Thu hồi</li>}
                </ul>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors"
            >
              {loading ? 'Đang xử lý...' : '✅ Cấp role'}
            </button>
          </form>

          {opResult && (
            <div className={`mt-4 rounded-lg p-4 ${opResult.type === 'success'
              ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
              {opResult.type === 'success' ? (
                <div>
                  <p className="text-sm font-medium text-green-800">✓ Đã cấp role thành công</p>
                  <p className="text-xs text-green-600 mt-0.5">
                    Ví có thể đăng nhập với role <strong>{opResult.data?.role}</strong>
                  </p>
                </div>
              ) : (
                <p className="text-sm text-red-700">{opResult.msg}</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
