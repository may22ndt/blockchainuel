import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiService } from '../services/api';
import LoadingSpinner from '../components/LoadingSpinner';
import { ETHERSCAN_BASE_URL } from '../config/contract';

const EVENT_NAMES = [
  'CapNhatTrangThai', 'NhaSanXuatAdded', 'DonViKiemDinhAdded',
  'DonViVanChuyenAdded', 'NhaThuocAdded', 'RoleRevoked', 'RoleActivated',
];

const formatTs = (ts) => {
  if (!ts) return '-';
  return new Date(ts * 1000).toLocaleString('vi-VN');
};

export default function BlockchainEvents() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ event_name: '', lot_id: '', wallet: '', limit: 100 });

  const fetchEvents = async () => {
    setLoading(true);
    try {
      const params = { limit: filters.limit };
      if (filters.event_name) params.event_name = filters.event_name;
      if (filters.lot_id) params.lot_id = filters.lot_id;
      if (filters.wallet) params.wallet = filters.wallet;
      const res = await apiService.getBlockchainEvents(params);
      setEvents(res.data || []);
    } catch {
      setEvents([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchEvents(); }, []);

  const STAGE_TEXT = ['Đã tạo', 'Đã SX', 'Đã KĐ', 'Đang VC', 'Đã nhận', 'Đã bán', 'Thu hồi', 'Đã hủy'];

  return (
    <div>
      <div className="flex items-center gap-2 mb-6">
        <Link to="/blockchain" className="text-blue-600 hover:underline text-sm">← Blockchain</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">Events</span>
      </div>

      <h1 className="text-2xl font-bold text-gray-900 mb-4">Blockchain Events</h1>

      {/* Filters */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 mb-5">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Tên event</label>
            <select
              value={filters.event_name}
              onChange={(e) => setFilters((f) => ({ ...f, event_name: e.target.value }))}
              className="w-full border border-gray-300 rounded px-2 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Tất cả</option>
              {EVENT_NAMES.map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Lot ID</label>
            <input
              type="number"
              value={filters.lot_id}
              onChange={(e) => setFilters((f) => ({ ...f, lot_id: e.target.value }))}
              placeholder="VD: 1"
              className="w-full border border-gray-300 rounded px-2 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Địa chỉ ví</label>
            <input
              value={filters.wallet}
              onChange={(e) => setFilters((f) => ({ ...f, wallet: e.target.value }))}
              placeholder="0x..."
              className="w-full border border-gray-300 rounded px-2 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={fetchEvents}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white py-1.5 rounded text-sm font-medium transition-colors"
            >
              Lọc
            </button>
          </div>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : events.length === 0 ? (
        <div className="text-center py-12 text-gray-400">
          <p className="text-3xl mb-2">⛓</p>
          <p>Không có event phù hợp</p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-100 flex justify-between items-center">
            <span className="text-sm font-medium text-gray-700">{events.length} events</span>
          </div>
          <div className="divide-y divide-gray-100 max-h-[600px] overflow-y-auto">
            {events.map((ev, i) => (
              <div key={ev._id || i} className="px-4 py-3 hover:bg-gray-50 transition-colors">
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-semibold bg-blue-100 text-blue-700 px-2 py-0.5 rounded">
                        {ev.event_name}
                      </span>
                      {ev.lot_id !== undefined && (
                        <span className="text-xs text-gray-500">Lot #{ev.lot_id}</span>
                      )}
                      {ev.stage_text && (
                        <span className="text-xs text-gray-600">→ {ev.stage_text}</span>
                      )}
                    </div>
                    {ev.tx_hash && (
                      <a
                        href={`${ETHERSCAN_BASE_URL}/tx/${ev.tx_hash}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-mono text-blue-400 hover:underline mt-1 block"
                      >
                        {ev.tx_hash.slice(0, 26)}...
                      </a>
                    )}
                  </div>
                  <div className="text-right ml-2 flex-shrink-0">
                    <p className="text-xs text-gray-400">{formatTs(ev.timestamp)}</p>
                    {ev.block_number && (
                      <p className="text-xs text-gray-300">Block #{ev.block_number}</p>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
