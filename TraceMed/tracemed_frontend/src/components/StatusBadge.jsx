import React from 'react';
import { STATUS_COLORS } from '../config/contract';

const STATUS_VI = {
  Created: 'Đã tạo',
  Produced: 'Đã sản xuất',
  Inspected: 'Đã kiểm định',
  InTransit: 'Đang vận chuyển',
  Delivered: 'Đã nhận',
  Sold: 'Đã bán',
  Recalled: 'Đã thu hồi',
  Cancelled: 'Đã hủy',
  pending: 'Đang chờ',
  synced: 'Đã đồng bộ',
  failed: 'Thất bại',
  skipped: 'Bỏ qua',
  disabled: 'Tắt',
};

export default function StatusBadge({ status, className = '' }) {
  const colorClass = STATUS_COLORS[status] || 'bg-gray-100 text-gray-600';
  const label = STATUS_VI[status] || status;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${colorClass} ${className}`}>
      {label}
    </span>
  );
}
