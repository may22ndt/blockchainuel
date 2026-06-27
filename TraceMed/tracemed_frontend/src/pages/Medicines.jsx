import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { useAuth } from '../context/AuthContext';
import toast from 'react-hot-toast';

export default function Medicines() {
  const [medicines, setMedicines] = useState([]);
  const [pagination, setPagination] = useState({ has_more: false, next_cursor: null });
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(null);
  const { isAdmin, isManufacturer, isAuthenticated, accessToken } = useAuth();
  const navigate = useNavigate();

  const fetchMedicines = async (cursor = null) => {
    setLoading(true);
    try {
      const params = { limit: 20 };
      if (cursor) params.cursor = cursor;
      const res = await apiService.getMedicines(params);
      setMedicines((prev) => cursor ? [...prev, ...res.data] : res.data);
      setPagination(res.pagination);
    } catch {
      toast.error('Lỗi tải danh sách thuốc');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchMedicines(); }, []);

  const handleDelete = async (id, name) => {
    if (!window.confirm(`Xóa thuốc "${name}"?`)) return;
    setDeleting(id);
    try {
      await apiService.deleteMedicine(id, accessToken);
      toast.success('Đã xóa thuốc');
      setMedicines((prev) => prev.filter((m) => m._id !== id));
    } catch (err) {
      toast.error(err?.response?.data?.message || 'Lỗi xóa thuốc');
    } finally {
      setDeleting(null);
    }
  };

  const canEdit = isAdmin() || isManufacturer();

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Danh sách thuốc</h1>
          <p className="text-sm text-gray-500 mt-1">Tất cả lô thuốc trong hệ thống</p>
        </div>
        {canEdit && (
          <Link
            to="/medicines/create"
            className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
          >
            + Thêm thuốc
          </Link>
        )}
      </div>

      {loading && medicines.length === 0 ? (
        <LoadingSpinner />
      ) : medicines.length === 0 ? (
        <div className="text-center py-16 text-gray-400">
          <p className="text-4xl mb-2">📦</p>
          <p>Chưa có thuốc nào trong hệ thống</p>
        </div>
      ) : (
        <>
          <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Tên thuốc</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Số lô</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Nhà SX</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Trạng thái</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Blockchain</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">HSD</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {medicines.map((med) => (
                  <tr key={med._id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3">
                      <Link to={`/medicines/${med._id}`} className="text-blue-600 hover:underline font-medium text-sm">
                        {med.name}
                      </Link>
                      {med.medicine_code && (
                        <p className="text-xs text-gray-400">{med.medicine_code}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Link to={`/batch/${med.batch_number}`} className="text-xs font-mono text-blue-500 hover:underline">
                        {med.batch_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600">{med.manufacturer}</td>
                    <td className="px-4 py-3"><StatusBadge status={med.status} /></td>
                    <td className="px-4 py-3"><StatusBadge status={med.blockchain_sync_status} /></td>
                    <td className="px-4 py-3 text-sm text-gray-500">{med.expiration_date || '-'}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex items-center gap-2 justify-end">
                        <Link
                          to={`/medicines/${med._id}`}
                          className="text-xs text-blue-600 hover:underline"
                        >
                          Chi tiết
                        </Link>
                        {canEdit && (
                          <button
                            onClick={() => handleDelete(med._id, med.name)}
                            disabled={deleting === med._id}
                            className="text-xs text-red-500 hover:text-red-700 disabled:opacity-50"
                          >
                            Xóa
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {pagination.has_more && (
            <div className="text-center mt-4">
              <button
                onClick={() => fetchMedicines(pagination.next_cursor)}
                disabled={loading}
                className="text-blue-600 hover:underline text-sm disabled:opacity-50"
              >
                {loading ? 'Đang tải...' : 'Tải thêm'}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
