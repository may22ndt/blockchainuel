import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { apiService } from '../services/api';
import { ROLE_LABELS } from '../config/contract';
import StatusBadge from '../components/StatusBadge';

const QuickAction = ({ to, icon, label, desc, color }) => {
  const colors = {
    blue: 'bg-blue-50 border-blue-200 hover:border-blue-400',
    green: 'bg-green-50 border-green-200 hover:border-green-400',
    purple: 'bg-purple-50 border-purple-200 hover:border-purple-400',
    orange: 'bg-orange-50 border-orange-200 hover:border-orange-400',
    red: 'bg-red-50 border-red-200 hover:border-red-400',
  };
  return (
    <Link to={to} className={`block border rounded-xl p-4 transition-all ${colors[color]}`}>
      <span className="text-2xl">{icon}</span>
      <p className="text-sm font-semibold text-gray-800 mt-2">{label}</p>
      <p className="text-xs text-gray-500 mt-0.5">{desc}</p>
    </Link>
  );
};

export default function Dashboard() {
  const { user, isAdmin, isManufacturer, isInspector, isLogistics, isPharmacy } = useAuth();
  const [recentMeds, setRecentMeds] = useState([]);
  const [blockchainStatus, setBlockchainStatus] = useState(null);

  useEffect(() => {
    apiService.getMedicines({ limit: 5 })
      .then((res) => setRecentMeds(res.data || []))
      .catch(() => {});
    apiService.getBlockchainStatus()
      .then((res) => setBlockchainStatus(res.data))
      .catch(() => {});
  }, []);

  const role = user?.roles?.[0] || '';

  return (
    <div>
      {/* Welcome */}
      <div className="bg-gradient-to-r from-blue-800 to-blue-600 rounded-2xl p-6 text-white mb-6">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-blue-200 text-sm mb-1">Xin chào!</p>
            <h1 className="text-2xl font-bold">{ROLE_LABELS[role] || role}</h1>
            <p className="text-blue-200 text-sm font-mono mt-1">
              {user?.wallet_address?.slice(0, 8)}...{user?.wallet_address?.slice(-6)}
            </p>
          </div>
          <div className="text-right">
            <div className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium ${
              !blockchainStatus?.blockchain_enabled ? 'bg-gray-400/20 text-gray-200' :
              blockchainStatus?.connected ? 'bg-green-400/20 text-green-200' : 'bg-red-400/20 text-red-200'
            }`}>
              <span className={`w-2 h-2 rounded-full ${
                !blockchainStatus?.blockchain_enabled ? 'bg-gray-400' :
                blockchainStatus?.connected ? 'bg-green-400' : 'bg-red-400'
              }`} />
              {!blockchainStatus?.blockchain_enabled ? 'Blockchain Offline Mode' :
               blockchainStatus?.connected ? 'Blockchain Online' : 'Blockchain Offline'}
            </div>
          </div>
        </div>
      </div>

      {/* Quick actions by role */}
      <div className="mb-6">
        <h2 className="text-base font-semibold text-gray-700 mb-3">Thao tác nhanh</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <QuickAction to="/search" icon="🔍" label="Tra cứu thuốc" desc="Tìm kiếm theo tên, mã, số lô" color="blue" />
          <QuickAction to="/medicines" icon="📦" label="Danh sách thuốc" desc="Xem tất cả lô thuốc" color="blue" />
          {(isAdmin() || isManufacturer()) && (
            <QuickAction to="/medicines/create" icon="➕" label="Thêm lô thuốc" desc="Tạo lô thuốc mới" color="green" />
          )}
          <QuickAction to="/records/create" icon="📋" label="Cập nhật trạng thái" desc="Ghi nhận hành trình lô" color="orange" />
          <QuickAction to="/blockchain" icon="⛓" label="Blockchain" desc="Trạng thái kết nối" color="purple" />
          <QuickAction to="/blockchain/events" icon="📡" label="Events" desc="Xem sự kiện on-chain" color="purple" />
          {(isAdmin()) && (
            <>
              <QuickAction to="/blockchain/audit" icon="🔎" label="Audit đồng bộ" desc="Kiểm tra tính nhất quán" color="orange" />
              <QuickAction to="/admin/roles" icon="👤" label="Quản lý role" desc="Thêm/thu hồi quyền" color="red" />
            </>
          )}
        </div>
      </div>

      {/* Blockchain counters */}
      {blockchainStatus?.counters && (
        <div className="mb-6">
          <h2 className="text-base font-semibold text-gray-700 mb-3">Thống kê on-chain</h2>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {[
              { label: 'Lô thuốc', value: blockchainStatus.counters.loThuoc },
              { label: 'Nhà sản xuất', value: blockchainStatus.counters.nhaSanXuat },
              { label: 'Đơn vị KĐ', value: blockchainStatus.counters.donViKiemDinh },
              { label: 'Đơn vị VC', value: blockchainStatus.counters.donViVanChuyen },
              { label: 'Nhà thuốc', value: blockchainStatus.counters.nhaThuoc },
            ].map(({ label, value }) => (
              <div key={label} className="bg-white border border-gray-200 rounded-xl p-3 text-center">
                <p className="text-xs text-gray-500">{label}</p>
                <p className="text-xl font-bold text-gray-800">{value}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent medicines */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-gray-800">Thuốc gần đây</h2>
          <Link to="/medicines" className="text-sm text-blue-600 hover:underline">Xem tất cả →</Link>
        </div>
        {recentMeds.length === 0 ? (
          <p className="text-sm text-gray-400">Chưa có dữ liệu</p>
        ) : (
          <div className="divide-y divide-gray-100">
            {recentMeds.map((med) => (
              <div key={med._id} className="py-2.5 flex items-center justify-between">
                <div>
                  <Link to={`/medicines/${med._id}`} className="text-sm font-medium text-blue-600 hover:underline">
                    {med.name}
                  </Link>
                  <p className="text-xs text-gray-400">{med.batch_number} · {med.manufacturer}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={med.status} />
                  <StatusBadge status={med.blockchain_sync_status} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
