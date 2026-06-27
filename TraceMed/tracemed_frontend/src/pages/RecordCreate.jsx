import React, { useState } from 'react';
import { useNavigate, Link, useSearchParams } from 'react-router-dom';
import { apiService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { RECORD_STATUSES_BY_ROLE } from '../config/contract';
import toast from 'react-hot-toast';

const ALL_STATUSES = ['Produced', 'Inspected', 'InTransit', 'Delivered', 'Sold', 'Recalled', 'Cancelled'];

const STATUS_VI = {
  Produced: 'Đã sản xuất',
  Inspected: 'Đã kiểm định',
  InTransit: 'Đang vận chuyển',
  Delivered: 'Đã nhận',
  Sold: 'Đã bán',
  Recalled: 'Thu hồi',
  Cancelled: 'Hủy lô',
};

export default function RecordCreate() {
  const [searchParams] = useSearchParams();
  const [form, setForm] = useState({
    batch_number: searchParams.get('batch') || '',
    location: '',
    status: '',
    temperature: '',
    humidity: '',
    quality_status: '',
    note: '',
  });
  const [loading, setLoading] = useState(false);
  const { accessToken, user, hasRole } = useAuth();
  const navigate = useNavigate();

  const userRole = user?.roles?.[0] || '';
  const allowedStatuses = RECORD_STATUSES_BY_ROLE[userRole] || ALL_STATUSES;

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.batch_number || !form.status || !form.location) {
      toast.error('Vui lòng điền đầy đủ các trường bắt buộc');
      return;
    }
    if ((form.status === 'Recalled') && form.note.length < 10) {
      toast.error('Lý do thu hồi phải có ít nhất 10 ký tự');
      return;
    }
    if ((form.status === 'Cancelled') && form.note.length < 5) {
      toast.error('Lý do hủy phải có ít nhất 5 ký tự');
      return;
    }

    setLoading(true);
    try {
      const payload = { ...form };
      if (!payload.temperature) delete payload.temperature;
      if (!payload.humidity) delete payload.humidity;
      if (!payload.quality_status) delete payload.quality_status;

      const res = await apiService.createRecord(payload, accessToken);
      toast.success('Cập nhật trạng thái thành công!');
      navigate(`/batch/${form.batch_number}`);
    } catch (err) {
      const msg = err?.response?.data?.message || 'Lỗi tạo record';
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-xl mx-auto">
      <div className="flex items-center gap-2 mb-6">
        <Link to="/medicines" className="text-blue-600 hover:underline text-sm">← Danh sách thuốc</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">Cập nhật trạng thái lô thuốc</span>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h1 className="text-xl font-bold text-gray-900 mb-6">Cập nhật hành trình lô thuốc</h1>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Số lô sản xuất <span className="text-red-500">*</span>
            </label>
            <input
              name="batch_number"
              value={form.batch_number}
              onChange={handleChange}
              placeholder="VD: BATCH-001"
              required
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Trạng thái mới <span className="text-red-500">*</span>
            </label>
            <select
              name="status"
              value={form.status}
              onChange={handleChange}
              required
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Chọn trạng thái</option>
              {allowedStatuses.map((s) => (
                <option key={s} value={s}>{STATUS_VI[s] || s} ({s})</option>
              ))}
            </select>
            <p className="text-xs text-gray-400 mt-0.5">
              Vai trò của bạn ({userRole}): chỉ được cập nhật {allowedStatuses.join(', ')}
            </p>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Vị trí <span className="text-red-500">*</span>
            </label>
            <input
              name="location"
              value={form.location}
              onChange={handleChange}
              placeholder="VD: Kho A - Nhà máy Hà Nội"
              required
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Chất lượng</label>
              <select
                name="quality_status"
                value={form.quality_status}
                onChange={handleChange}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="">Không xác định</option>
                <option value="Passed">Đạt (Passed)</option>
                <option value="Failed">Không đạt (Failed)</option>
                <option value="Pending">Đang chờ (Pending)</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Nhiệt độ (°C)</label>
              <input
                type="number"
                name="temperature"
                value={form.temperature}
                onChange={handleChange}
                placeholder="VD: 25"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Ghi chú / Lý do
              {(form.status === 'Recalled') && <span className="text-red-500"> * (ít nhất 10 ký tự)</span>}
              {(form.status === 'Cancelled') && <span className="text-red-500"> * (ít nhất 5 ký tự)</span>}
            </label>
            <textarea
              name="note"
              value={form.note}
              onChange={handleChange}
              rows={3}
              placeholder={
                form.status === 'Recalled' ? 'Lý do thu hồi lô thuốc (ít nhất 10 ký tự)...' :
                form.status === 'Cancelled' ? 'Lý do hủy lô thuốc (ít nhất 5 ký tự)...' :
                'Ghi chú thêm (tùy chọn)...'
              }
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {form.status === 'Inspected' && (
            <div className="bg-indigo-50 rounded-lg p-3 text-sm text-indigo-700">
              Kiểm định với chất lượng <strong>Failed/Rejected</strong> sẽ khiến lô thuốc bị thu hồi trên blockchain.
            </div>
          )}

          <div className="bg-yellow-50 rounded-lg p-3 text-sm text-yellow-700">
            Khi blockchain bật, trạng thái sẽ được cập nhật on-chain qua worker (trạng thái <strong>pending</strong>).
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="submit"
              disabled={loading}
              className="flex-1 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors"
            >
              {loading ? 'Đang gửi...' : 'Cập nhật trạng thái'}
            </button>
            <Link
              to="/medicines"
              className="px-6 py-2.5 border border-gray-300 rounded-lg text-sm text-gray-700 hover:bg-gray-50 transition-colors"
            >
              Hủy
            </Link>
          </div>
        </form>
      </div>
    </div>
  );
}
