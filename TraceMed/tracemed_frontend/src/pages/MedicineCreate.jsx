import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { apiService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import toast from 'react-hot-toast';

const Input = ({ label, name, value, onChange, type = 'text', required, placeholder, hint }) => (
  <div>
    <label className="block text-sm font-medium text-gray-700 mb-1">
      {label} {required && <span className="text-red-500">*</span>}
    </label>
    <input
      type={type}
      name={name}
      value={value}
      onChange={onChange}
      required={required}
      placeholder={placeholder}
      className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
    />
    {hint && <p className="text-xs text-gray-400 mt-0.5">{hint}</p>}
  </div>
);

export default function MedicineCreate() {
  const [form, setForm] = useState({
    name: '', generic_name: '', dosage_form: '', strength: '', category: '',
    manufacturer: '', batch_number: '', medicine_code: '',
    manufacture_date: '', expiration_date: '', description: '',
    location: '', storage_condition: '', quality_status: 'Pending',
    temperature: '', humidity: '',
  });
  const [loading, setLoading] = useState(false);
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const payload = { ...form };
      if (!payload.temperature) delete payload.temperature;
      if (!payload.humidity) delete payload.humidity;
      if (!payload.medicine_code) delete payload.medicine_code;

      const res = await apiService.createMedicine(payload, accessToken);
      toast.success('Tạo thuốc thành công!');
      navigate(`/medicines/${res.data.id}`);
    } catch (err) {
      const msg = err?.response?.data?.message || err?.response?.data?.errors
        ? JSON.stringify(err.response.data.errors)
        : 'Lỗi tạo thuốc';
      toast.error(typeof msg === 'string' ? msg : 'Dữ liệu không hợp lệ');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto">
      <div className="flex items-center gap-2 mb-6">
        <Link to="/medicines" className="text-blue-600 hover:underline text-sm">← Danh sách thuốc</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">Thêm thuốc mới</span>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h1 className="text-xl font-bold text-gray-900 mb-6">Thêm lô thuốc mới</h1>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-2 gap-4">
            <div className="col-span-2">
              <Input label="Tên thuốc" name="name" value={form.name} onChange={handleChange} required placeholder="VD: Paracetamol 500mg" />
            </div>
            <Input label="Tên hoạt chất" name="generic_name" value={form.generic_name} onChange={handleChange} placeholder="VD: Paracetamol" />
            <Input label="Hàm lượng" name="strength" value={form.strength} onChange={handleChange} placeholder="VD: 500mg" />
            <Input label="Dạng bào chế" name="dosage_form" value={form.dosage_form} onChange={handleChange} placeholder="VD: Viên nén" />
            <Input label="Phân loại" name="category" value={form.category} onChange={handleChange} placeholder="VD: Giảm đau, hạ sốt" />
            <div className="col-span-2">
              <Input label="Nhà sản xuất" name="manufacturer" value={form.manufacturer} onChange={handleChange} required placeholder="VD: DHG Pharma" />
            </div>
            <Input label="Số lô sản xuất" name="batch_number" value={form.batch_number} onChange={handleChange} required placeholder="VD: BATCH-001" hint="Phải là duy nhất trong hệ thống" />
            <Input label="Mã thuốc" name="medicine_code" value={form.medicine_code} onChange={handleChange} placeholder="VD: MED-001" hint="Tùy chọn, phải là duy nhất" />
            <Input label="Ngày sản xuất" name="manufacture_date" value={form.manufacture_date} onChange={handleChange} type="date" />
            <Input label="Hạn sử dụng" name="expiration_date" value={form.expiration_date} onChange={handleChange} type="date" required />
            <div className="col-span-2">
              <Input label="Vị trí lưu kho" name="location" value={form.location} onChange={handleChange} placeholder="VD: Kho A - Tầng 2" />
            </div>
            <div className="col-span-2">
              <Input label="Điều kiện bảo quản" name="storage_condition" value={form.storage_condition} onChange={handleChange} placeholder="VD: Bảo quản dưới 30°C, tránh ánh sáng" />
            </div>
            <Input label="Nhiệt độ (°C)" name="temperature" value={form.temperature} onChange={handleChange} type="number" placeholder="VD: 25" />
            <Input label="Độ ẩm (%)" name="humidity" value={form.humidity} onChange={handleChange} type="number" placeholder="VD: 60" />
            <div className="col-span-2">
              <label className="block text-sm font-medium text-gray-700 mb-1">Mô tả</label>
              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                rows={3}
                placeholder="Mô tả thêm về lô thuốc..."
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          <div className="bg-blue-50 rounded-lg p-3 text-sm text-blue-700">
            Khi blockchain bật, lô thuốc sẽ được tạo on-chain sau khi worker xử lý (trạng thái <strong>pending</strong>).
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="submit"
              disabled={loading}
              className="flex-1 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-2.5 rounded-lg font-medium transition-colors"
            >
              {loading ? 'Đang tạo...' : 'Tạo lô thuốc'}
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
