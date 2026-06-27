import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';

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

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-1">Tra cứu thuốc</h1>
        <p className="text-gray-500 text-sm">Tìm theo tên thuốc, mã thuốc, số lô sản xuất</p>
      </div>

      <form onSubmit={handleSearch} className="mb-6">
        <div className="flex gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Nhập tên thuốc, mã thuốc hoặc số lô..."
            className="flex-1 border border-gray-300 rounded-lg px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-6 py-3 rounded-lg font-medium transition-colors"
          >
            {loading ? 'Đang tìm...' : 'Tìm kiếm'}
          </button>
        </div>
      </form>

      {loading && <LoadingSpinner text="Đang tìm kiếm..." />}
      {error && <p className="text-red-500 text-sm">{error}</p>}

      {results !== null && !loading && (
        <div>
          <p className="text-sm text-gray-600 mb-4">
            Tìm thấy <strong>{results.length}</strong> kết quả cho "{searchParams.get('q')}"
          </p>
          {results.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <p className="text-4xl mb-2">🔍</p>
              <p>Không tìm thấy kết quả phù hợp</p>
            </div>
          ) : (
            <div className="grid gap-3">
              {results.map((med) => (
                <div key={med._id} className="bg-white border border-gray-200 rounded-lg p-4 hover:border-blue-300 transition-colors">
                  <div className="flex items-start justify-between">
                    <div>
                      <Link to={`/medicines/${med._id}`} className="text-blue-600 hover:underline font-semibold">
                        {med.name}
                      </Link>
                      <p className="text-sm text-gray-500 mt-0.5">
                        Mã: {med.medicine_code || '-'} &nbsp;|&nbsp; Lô: {med.batch_number}
                      </p>
                      <p className="text-sm text-gray-600 mt-1">Nhà SX: {med.manufacturer}</p>
                    </div>
                    <div className="flex flex-col items-end gap-1">
                      <StatusBadge status={med.status} />
                      <Link
                        to={`/batch/${med.batch_number}`}
                        className="text-xs text-blue-500 hover:underline"
                      >
                        Xem lịch sử lô →
                      </Link>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {results === null && !loading && (
        <div className="text-center py-16 text-gray-400">
          <p className="text-5xl mb-3">💊</p>
          <p className="text-lg font-medium text-gray-500">Nhập từ khóa để tìm kiếm thuốc</p>
          <p className="text-sm mt-1">Hỗ trợ tìm theo tên, mã thuốc, số lô sản xuất</p>
        </div>
      )}
    </div>
  );
}
