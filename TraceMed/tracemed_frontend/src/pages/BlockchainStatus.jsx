import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiService } from '../services/api';
import LoadingSpinner from '../components/LoadingSpinner';
import { useAuth } from '../context/AuthContext';
import { ETHERSCAN_BASE_URL } from '../config/contract';

const Card = ({ label, value, sub, color = 'blue' }) => {
  const colors = {
    blue: 'bg-blue-50 border-blue-200',
    green: 'bg-green-50 border-green-200',
    red: 'bg-red-50 border-red-200',
    gray: 'bg-gray-50 border-gray-200',
  };
  return (
    <div className={`rounded-xl border p-4 ${colors[color]}`}>
      <p className="text-xs font-medium text-gray-500 uppercase">{label}</p>
      <p className="text-2xl font-bold text-gray-900 mt-1">{value ?? '-'}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  );
};

export default function BlockchainStatus() {
  const [status, setStatus] = useState(null);
  const [audit, setAudit] = useState(null);
  const [loading, setLoading] = useState(true);
  const { accessToken, isAdmin } = useAuth();

  useEffect(() => {
    const fetch = async () => {
      setLoading(true);
      try {
        const [sRes, aRes] = await Promise.allSettled([
          apiService.getBlockchainStatus(isAdmin() ? accessToken : null),
          apiService.getBlockchainAudit({ check_chain: false }),
        ]);
        if (sRes.status === 'fulfilled') setStatus(sRes.value.data);
        if (aRes.status === 'fulfilled') setAudit(aRes.value.data);
      } finally {
        setLoading(false);
      }
    };
    fetch();
  }, [accessToken, isAdmin]);

  if (loading) return <LoadingSpinner />;

  const connected = status?.connected;
  const enabled = status?.blockchain_enabled;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Trạng thái Blockchain</h1>
          <p className="text-sm text-gray-500 mt-1">Ethereum Sepolia testnet</p>
        </div>
        <div className="flex gap-2">
          <Link to="/blockchain/events" className="text-sm text-blue-600 hover:underline">Events →</Link>
          <Link to="/blockchain/audit" className="text-sm text-blue-600 hover:underline ml-4">Audit →</Link>
        </div>
      </div>

      {/* Connection status */}
      <div className={`rounded-xl border p-4 mb-6 flex items-center gap-3 ${
        !enabled ? 'bg-gray-50 border-gray-200' :
        connected ? 'bg-green-50 border-green-200' : 'bg-red-50 border-red-200'
      }`}>
        <span className="text-2xl">{!enabled ? '⚙️' : connected ? '🟢' : '🔴'}</span>
        <div>
          <p className="font-semibold text-gray-800">
            {!enabled ? 'Blockchain ở chế độ offline (dữ liệu lưu MongoDB)' :
             connected ? 'Đã kết nối Sepolia' : 'Mất kết nối'}
          </p>
          {status?.contract_address && (
            <a
              href={`${ETHERSCAN_BASE_URL}/address/${status.contract_address}`}
              target="_blank"
              rel="noreferrer"
              className="text-xs font-mono text-blue-500 hover:underline"
            >
              Contract: {status.contract_address}
            </a>
          )}
        </div>
      </div>

      {/* Counters */}
      {status?.counters && (
        <div className="mb-6">
          <h2 className="text-base font-semibold text-gray-700 mb-3">Thống kê on-chain</h2>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <Card label="Lô thuốc" value={status.counters.loThuoc} color="blue" />
            <Card label="Nhà sản xuất" value={status.counters.nhaSanXuat} color="blue" />
            <Card label="Đơn vị KĐ" value={status.counters.donViKiemDinh} color="blue" />
            <Card label="Đơn vị VC" value={status.counters.donViVanChuyen} color="blue" />
            <Card label="Nhà thuốc" value={status.counters.nhaThuoc} color="blue" />
          </div>
        </div>
      )}

      {/* Audit summary */}
      {audit?.summary && (
        <div className="mb-6">
          <h2 className="text-base font-semibold text-gray-700 mb-3">Tóm tắt đồng bộ</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <Card label="Tổng lô" value={audit.summary.total} color="gray" />
            <Card label="Đã đồng bộ" value={audit.summary.synced} color="green" />
            <Card label="Đang chờ" value={audit.summary.pending} color="blue" />
            <Card label="Thất bại" value={audit.summary.failed} color={audit.summary.failed > 0 ? 'red' : 'gray'} />
          </div>
        </div>
      )}

      {/* Config info */}
      {status && (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <h2 className="text-base font-semibold text-gray-800 mb-3">Cấu hình</h2>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-xs text-gray-500">Chain ID</p>
              <p className="font-mono">{status.chain_id || '11155111'}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">Roles ready</p>
              <p className={status.roles_ready ? 'text-green-600' : 'text-red-500'}>
                {status.roles_ready ? '✓ Đầy đủ' : '✗ Thiếu role'}
              </p>
            </div>
            {status.missing_roles?.length > 0 && (
              <div className="col-span-2">
                <p className="text-xs text-gray-500">Thiếu</p>
                <p className="text-red-500">{status.missing_roles.join(', ')}</p>
              </div>
            )}
            {isAdmin() && status.private_key_set !== undefined && (
              <>
                <div>
                  <p className="text-xs text-gray-500">Admin key</p>
                  <p className={status.private_key_set ? 'text-green-600' : 'text-red-500'}>
                    {status.private_key_set ? '✓ Đã cấu hình' : '✗ Chưa cấu hình'}
                  </p>
                </div>
                {status.role_private_keys_set && (
                  <div className="col-span-2">
                    <p className="text-xs text-gray-500 mb-1">Role private keys</p>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(status.role_private_keys_set).map(([role, set]) => (
                        <span key={role} className={`text-xs px-2 py-0.5 rounded ${set ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-600'}`}>
                          {role}: {set ? '✓' : '✗'}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
