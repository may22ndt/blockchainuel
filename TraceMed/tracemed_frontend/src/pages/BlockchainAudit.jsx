import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';

export default function BlockchainAudit() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [checkChain, setCheckChain] = useState(false);

  const fetchAudit = async () => {
    setLoading(true);
    try {
      const res = await apiService.getBlockchainAudit({
        only_problems: onlyProblems,
        check_chain: checkChain,
      });
      setData(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchAudit(); }, []);

  const AUDIT_COLORS = {
    ok: 'bg-green-100 text-green-700',
    pending: 'bg-yellow-100 text-yellow-700',
    sync_failed: 'bg-red-100 text-red-700',
    missing_lot_id: 'bg-orange-100 text-orange-700',
    chain_read_failed: 'bg-red-100 text-red-700',
    status_mismatch: 'bg-orange-100 text-orange-700',
    chain_check_skipped: 'bg-gray-100 text-gray-600',
  };

  return (
    <div>
      <div className="flex items-center gap-2 mb-6">
        <Link to="/blockchain" className="text-blue-600 hover:underline text-sm">← Blockchain</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">Audit đồng bộ</span>
      </div>

      <h1 className="text-2xl font-bold text-gray-900 mb-4">Audit đồng bộ MongoDB - Blockchain</h1>

      <div className="bg-white rounded-xl border border-gray-200 p-4 mb-5">
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={checkChain} onChange={(e) => setCheckChain(e.target.checked)} className="rounded" />
            Đọc trực tiếp từ chain
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} className="rounded" />
            Chỉ hiện vấn đề
          </label>
          <button
            onClick={fetchAudit}
            className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-1.5 rounded text-sm font-medium transition-colors"
          >
            Refresh
          </button>
        </div>
      </div>

      {loading ? <LoadingSpinner /> : (
        <>
          {/* Summary */}
          {data?.summary && (
            <div className="grid grid-cols-3 md:grid-cols-7 gap-3 mb-6">
              {[
                { label: 'Tổng', key: 'total', color: 'bg-gray-50' },
                { label: 'OK', key: 'ok', color: 'bg-green-50' },
                { label: 'Đang chờ', key: 'pending', color: 'bg-yellow-50' },
                { label: 'Đã sync', key: 'synced', color: 'bg-green-50' },
                { label: 'Lỗi', key: 'failed', color: 'bg-red-50' },
                { label: 'Bỏ qua', key: 'skipped', color: 'bg-gray-50' },
                { label: 'Lệch', key: 'status_mismatch', color: 'bg-orange-50' },
              ].map(({ label, key, color }) => (
                <div key={key} className={`${color} rounded-lg border border-gray-200 p-3 text-center`}>
                  <p className="text-xs text-gray-500">{label}</p>
                  <p className="text-xl font-bold text-gray-800">{data.summary[key] ?? 0}</p>
                </div>
              ))}
            </div>
          )}

          {/* Items */}
          {data?.items && (
            <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
              <table className="min-w-full divide-y divide-gray-200 text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Thuốc</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Số lô</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">TT MongoDB</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">TT Blockchain</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Lot ID</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Audit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {data.items.map((item) => (
                    <tr key={item.medicine_id} className="hover:bg-gray-50">
                      <td className="px-4 py-3">
                        <Link to={`/medicines/${item.medicine_id}`} className="text-blue-600 hover:underline">
                          {item.name}
                        </Link>
                        {item.medicine_code && <p className="text-xs text-gray-400">{item.medicine_code}</p>}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{item.batch_number}</td>
                      <td className="px-4 py-3"><StatusBadge status={item.mongo_status} /></td>
                      <td className="px-4 py-3">
                        {item.blockchain_status ? <StatusBadge status={item.blockchain_status} /> : (
                          <span className="text-xs text-gray-400">-</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {item.blockchain_lot_id ? (
                          <Link to={`/blockchain/lots/${item.blockchain_lot_id}`}
                            className="text-blue-500 hover:underline font-mono text-xs">
                            #{item.blockchain_lot_id}
                          </Link>
                        ) : '-'}
                      </td>
                      <td className="px-4 py-3">
                        <span className={`text-xs px-2 py-0.5 rounded font-medium ${AUDIT_COLORS[item.audit_status] || 'bg-gray-100 text-gray-600'}`}>
                          {item.audit_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
