import React, { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { ETHERSCAN_BASE_URL } from '../config/contract';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';

const Field = ({ label, value, mono }) => (
  <div>
    <p className="text-xs text-gray-500 mb-0.5">{label}</p>
    <p className={`text-sm text-gray-800 ${mono ? 'font-mono break-all' : ''}`}>{value || '-'}</p>
  </div>
);

export default function MedicineDetail() {
  const { id } = useParams();
  const [medicine, setMedicine] = useState(null);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const { isAdmin, isManufacturer, accessToken } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const fetchAll = async () => {
      setLoading(true);
      try {
        const [medRes, recRes] = await Promise.all([
          apiService.getMedicine(id),
          apiService.getRecordsByMedicine(id, { limit: 50 }),
        ]);
        setMedicine(medRes.data);
        setRecords(recRes.data || []);
      } catch (err) {
        toast.error(err?.response?.data?.message || 'Không tìm thấy thuốc');
        navigate('/medicines');
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, [id, navigate]);

  if (loading) return <LoadingSpinner />;
  if (!medicine) return null;

  const etherscanTxUrl = medicine.blockchain_hash
    ? `${ETHERSCAN_BASE_URL}/tx/${medicine.blockchain_hash}`
    : null;
  const etherscanContractUrl = `${ETHERSCAN_BASE_URL}/address/0xf9592BDC391C778F2BE7Eb3F736784e505E0B534`;

  return (
    <div>
      <div className="flex items-center gap-2 mb-6">
        <Link to="/medicines" className="text-blue-600 hover:underline text-sm">← Danh sách thuốc</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">{medicine.name}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Thông tin cơ bản */}
          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h1 className="text-xl font-bold text-gray-900">{medicine.name}</h1>
                {medicine.generic_name && (
                  <p className="text-sm text-gray-500">({medicine.generic_name})</p>
                )}
              </div>
              <StatusBadge status={medicine.status} className="text-sm" />
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <Field label="Mã thuốc" value={medicine.medicine_code} />
              <Field label="Số lô" value={medicine.batch_number} />
              <Field label="Nhà sản xuất" value={medicine.manufacturer} />
              <Field label="Dạng bào chế" value={medicine.dosage_form} />
              <Field label="Hàm lượng" value={medicine.strength} />
              <Field label="Phân loại" value={medicine.category} />
              <Field label="Ngày sản xuất" value={medicine.manufacture_date} />
              <Field label="Hạn sử dụng" value={medicine.expiration_date} />
              <Field label="Vị trí" value={medicine.location} />
              <Field label="Điều kiện bảo quản" value={medicine.storage_condition} />
              <Field label="Chất lượng" value={medicine.quality_status} />
              <Field label="Nhiệt độ (°C)" value={medicine.temperature} />
              <Field label="Độ ẩm (%)" value={medicine.humidity} />
            </div>
            {medicine.description && (
              <div className="mt-4 pt-4 border-t border-gray-100">
                <p className="text-xs text-gray-500 mb-1">Mô tả</p>
                <p className="text-sm text-gray-700">{medicine.description}</p>
              </div>
            )}
          </div>

          {/* Lịch sử record */}
          <div className="bg-white rounded-xl border border-gray-200 p-6">
            <h2 className="text-base font-semibold text-gray-800 mb-4">Lịch sử hành trình ({records.length})</h2>
            {records.length === 0 ? (
              <p className="text-sm text-gray-400">Chưa có record nào</p>
            ) : (
              <div className="space-y-3">
                {records.map((r) => (
                  <div key={r._id} className="flex gap-3 p-3 bg-gray-50 rounded-lg">
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={r.status} />
                        <span className="text-xs text-gray-500">{r.timestamp?.replace('T', ' ').slice(0, 19)}</span>
                      </div>
                      <p className="text-sm text-gray-700 mt-1">{r.location}</p>
                      {r.note && <p className="text-xs text-gray-500 mt-0.5">{r.note}</p>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Blockchain info */}
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-base font-semibold text-gray-800 mb-3">Blockchain</h2>
            <div className="space-y-3">
              <div>
                <p className="text-xs text-gray-500">Đồng bộ</p>
                <StatusBadge status={medicine.blockchain_sync_status} />
              </div>
              {medicine.blockchain_lot_id && (
                <div>
                  <p className="text-xs text-gray-500">Lot ID on-chain</p>
                  <Link to={`/blockchain/lots/${medicine.blockchain_lot_id}`}
                    className="text-sm font-mono text-blue-600 hover:underline">
                    #{medicine.blockchain_lot_id}
                  </Link>
                </div>
              )}
              {medicine.blockchain_hash && (
                <div>
                  <p className="text-xs text-gray-500">TX Hash</p>
                  <a href={etherscanTxUrl} target="_blank" rel="noreferrer"
                    className="text-xs font-mono text-blue-600 hover:underline break-all">
                    {medicine.blockchain_hash.slice(0, 20)}...
                  </a>
                </div>
              )}
              <a href={etherscanContractUrl} target="_blank" rel="noreferrer"
                className="block text-xs text-blue-500 hover:underline">
                Xem contract trên Etherscan →
              </a>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-base font-semibold text-gray-800 mb-3">Thao tác nhanh</h2>
            <div className="space-y-2">
              <Link
                to={`/batch/${medicine.batch_number}`}
                className="block w-full text-center bg-blue-50 hover:bg-blue-100 text-blue-700 py-2 rounded-lg text-sm font-medium transition-colors"
              >
                📋 Lịch sử & QR Code
              </Link>
              <Link
                to={`/records/create?batch=${medicine.batch_number}`}
                className="block w-full text-center bg-green-50 hover:bg-green-100 text-green-700 py-2 rounded-lg text-sm font-medium transition-colors"
              >
                ➕ Cập nhật trạng thái
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
