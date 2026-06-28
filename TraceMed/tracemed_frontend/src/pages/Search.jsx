import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { STAGE_MAP } from '../config/contract';
import toast from 'react-hot-toast';

const STAGES = [
  { key: 'Created',    label: 'Đã tạo',         icon: '🏭' },
  { key: 'Produced',   label: 'Đã sản xuất',     icon: '⚙️' },
  { key: 'Inspected',  label: 'Đã kiểm định',    icon: '✅' },
  { key: 'InTransit',  label: 'Đang vận chuyển', icon: '🚚' },
  { key: 'Delivered',  label: 'Đã nhận',         icon: '📦' },
  { key: 'Sold',       label: 'Đã bán',          icon: '💊' },
];

const TERMINAL = {
  Recalled:  { label: 'Đã thu hồi', icon: '⚠️', color: 'text-red-600 bg-red-50 border-red-200' },
  Cancelled: { label: 'Đã hủy',     icon: '🚫', color: 'text-gray-600 bg-gray-100 border-gray-200' },
};

function StageProgress({ status }) {
  if (!status) return null;
  if (TERMINAL[status]) {
    const t = TERMINAL[status];
    return (
      <div className={`mt-3 flex items-center gap-2 px-3 py-2 rounded-lg border text-sm font-medium ${t.color}`}>
        <span>{t.icon}</span> {t.label}
      </div>
    );
  }
  const currentIdx = STAGES.findIndex(s => s.key === status);
  return (
    <div className="mt-3">
      <div className="flex items-center gap-0">
        {STAGES.map((s, i) => {
          const done = i < currentIdx;
          const active = i === currentIdx;
          const last = i === STAGES.length - 1;
          return (
            <React.Fragment key={s.key}>
              <div className="flex flex-col items-center">
                <div className={`w-7 h-7 rounded-full flex items-center justify-center text-sm border-2 transition-colors ${
                  active ? 'bg-blue-600 border-blue-600 text-white' :
                  done   ? 'bg-green-500 border-green-500 text-white' :
                           'bg-white border-gray-300 text-gray-300'
                }`}>
                  {done ? '✓' : s.icon}
                </div>
                <span className={`text-[10px] mt-1 text-center leading-tight max-w-[52px] ${
                  active ? 'text-blue-600 font-semibold' :
                  done   ? 'text-green-600' : 'text-gray-300'
                }`}>{s.label}</span>
              </div>
              {!last && (
                <div className={`flex-1 h-0.5 mb-4 mx-0.5 ${done || active ? 'bg-green-400' : 'bg-gray-200'}`} />
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}

function MedicineCard({ med }) {
  const [expanded, setExpanded] = useState(false);
  const [history, setHistory] = useState(null);
  const [loadingHist, setLoadingHist] = useState(false);

  const toggleHistory = async () => {
    if (!expanded && !history) {
      setLoadingHist(true);
      try {
        const res = await apiService.getBatchHistory(med.batch_number);
        setHistory(res.data);
      } catch {
        toast.error('Không tải được lịch sử');
      } finally {
        setLoadingHist(false);
      }
    }
    setExpanded(v => !v);
  };

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-5 hover:border-blue-300 transition-colors">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <Link to={`/medicines/${med._id}`}
            className="text-blue-700 hover:underline font-semibold text-base">
            {med.name}
          </Link>
          {med.generic_name && (
            <span className="ml-2 text-xs text-gray-400">({med.generic_name})</span>
          )}
          <div className="flex flex-wrap gap-x-4 gap-y-0.5 mt-1 text-sm text-gray-500">
            {med.medicine_code && <span>Mã: <strong>{med.medicine_code}</strong></span>}
            <span>Lô: <strong>{med.batch_number}</strong></span>
            <span>NSX: {med.manufacturer}</span>
            {med.expiration_date && <span>HSD: {med.expiration_date}</span>}
          </div>
        </div>
        <div className="flex-shrink-0 text-right space-y-1">
          <StatusBadge status={med.status} />
          {med.blockchain_sync_status && med.blockchain_sync_status !== 'disabled' && (
            <div><StatusBadge status={med.blockchain_sync_status} /></div>
          )}
        </div>
      </div>

      {/* Stage progress */}
      <StageProgress status={med.status} />

      {/* Actions */}
      <div className="mt-4 flex flex-wrap gap-2">
        <button
          onClick={toggleHistory}
          className="text-xs px-3 py-1.5 bg-blue-50 hover:bg-blue-100 text-blue-700 rounded-lg font-medium transition-colors"
        >
          {expanded ? '▲ Ẩn hành trình' : '▼ Xem hành trình'}
        </button>
        <Link to={`/batch/${med.batch_number}`}
          className="text-xs px-3 py-1.5 bg-gray-50 hover:bg-gray-100 text-gray-700 rounded-lg font-medium transition-colors">
          📋 Lịch sử & QR Code
        </Link>
        <Link to={`/medicines/${med._id}`}
          className="text-xs px-3 py-1.5 bg-gray-50 hover:bg-gray-100 text-gray-700 rounded-lg font-medium transition-colors">
          Chi tiết →
        </Link>
      </div>

      {/* Inline history */}
      {expanded && (
        <div className="mt-4 border-t border-gray-100 pt-4">
          {loadingHist ? (
            <div className="flex justify-center py-4">
              <div className="w-5 h-5 border-2 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
            </div>
          ) : !history?.history?.length ? (
            <p className="text-sm text-gray-400">Chưa có lịch sử hành trình</p>
          ) : (
            <ol className="relative border-l border-gray-200 space-y-3 ml-3">
              {history.history.slice(0, 8).map((item, i) => (
                <li key={item._id || i} className="ml-5">
                  <span className={`absolute -left-2.5 w-5 h-5 rounded-full flex items-center justify-center text-[10px] border-2 border-white ${
                    item.source === 'blockchain' ? 'bg-blue-500' : 'bg-gray-400'
                  } text-white`}>
                    {item.source === 'blockchain' ? '⛓' : '📋'}
                  </span>
                  <div className="flex items-start gap-2 flex-wrap">
                    <StatusBadge status={item.stage_text || item.status} />
                    <span className="text-xs text-gray-400">
                      {item.timestamp
                        ? new Date(typeof item.timestamp === 'number'
                            ? item.timestamp * 1000
                            : item.timestamp).toLocaleString('vi-VN')
                        : ''}
                    </span>
                  </div>
                  {item.location && (
                    <p className="text-xs text-gray-600 mt-0.5">{item.location}</p>
                  )}
                  {item.note && (
                    <p className="text-xs text-gray-400">{item.note}</p>
                  )}
                </li>
              ))}
              {history.history.length > 8 && (
                <li className="ml-5">
                  <Link to={`/batch/${med.batch_number}`}
                    className="text-xs text-blue-500 hover:underline">
                    Xem tất cả {history.history.length} bước →
                  </Link>
                </li>
              )}
            </ol>
          )}
        </div>
      )}
    </div>
  );
}

export default function Search() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = useState(searchParams.get('q') || '');
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSearch = async (e) => {
    e?.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError('');
    setSearchParams({ q: query });
    try {
      const res = await apiService.search(query);
      setResults(res.data || []);
    } catch (err) {
      setError(err?.response?.data?.message || 'Lỗi tìm kiếm');
    } finally {
      setLoading(false);
    }
  };

  // Auto-search if URL already has ?q=
  useEffect(() => {
    const q = searchParams.get('q');
    if (q && results === null) {
      setQuery(q);
      handleSearch();
    }
  }, []);

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-1">Truy xuất nguồn gốc thuốc</h1>
        <p className="text-gray-500 text-sm">Tìm theo tên thuốc, mã thuốc, số lô sản xuất</p>
      </div>

      <form onSubmit={handleSearch} className="mb-6">
        <div className="flex gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Nhập tên thuốc, mã thuốc hoặc số lô (VD: BATCH001)..."
            className="flex-1 border border-gray-300 rounded-lg px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-6 py-3 rounded-lg font-medium transition-colors whitespace-nowrap"
          >
            {loading ? 'Đang tìm...' : '🔍 Tìm kiếm'}
          </button>
        </div>
      </form>

      {loading && <LoadingSpinner text="Đang tìm kiếm..." />}
      {error && <p className="text-red-500 text-sm">{error}</p>}

      {results !== null && !loading && (
        <div>
          <p className="text-sm text-gray-600 mb-4">
            Tìm thấy <strong>{results.length}</strong> kết quả cho "<em>{searchParams.get('q')}</em>"
          </p>
          {results.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <p className="text-4xl mb-2">🔍</p>
              <p>Không tìm thấy lô thuốc phù hợp</p>
              <p className="text-xs mt-1">Thử tìm theo tên thuốc, mã hoặc số lô chính xác hơn</p>
            </div>
          ) : (
            <div className="space-y-4">
              {results.map((med) => (
                <MedicineCard key={med._id} med={med} />
              ))}
            </div>
          )}
        </div>
      )}

      {results === null && !loading && (
        <div className="text-center py-16 text-gray-400">
          <p className="text-5xl mb-3">💊</p>
          <p className="text-lg font-medium text-gray-500">Nhập từ khóa để tra cứu</p>
          <p className="text-sm mt-1">Hỗ trợ tìm theo tên, mã thuốc, số lô sản xuất</p>
          <div className="mt-6 grid grid-cols-3 gap-4 max-w-sm mx-auto text-center">
            {[
              { icon: '🏭', text: 'Sản xuất' },
              { icon: '✅', text: 'Kiểm định' },
              { icon: '🚚', text: 'Vận chuyển' },
              { icon: '📦', text: 'Nhận hàng' },
              { icon: '💊', text: 'Bán ra' },
              { icon: '🔍', text: 'Truy xuất' },
            ].map(({ icon, text }) => (
              <div key={text} className="bg-gray-50 rounded-lg p-2">
                <p className="text-xl">{icon}</p>
                <p className="text-xs text-gray-400 mt-0.5">{text}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
