export const CONTRACT_ADDRESS = '0xf9592BDC391C778F2BE7Eb3F736784e505E0B534';
export const CHAIN_ID = 11155111; // Sepolia testnet
export const CHAIN_NAME = 'Ethereum Sepolia';
export const ETHERSCAN_BASE_URL = 'https://sepolia.etherscan.io';

export const STAGE_MAP = {
  0: { label: 'Đã tạo', color: 'gray', en: 'Created' },
  1: { label: 'Đã sản xuất', color: 'blue', en: 'Produced' },
  2: { label: 'Đã kiểm định', color: 'indigo', en: 'Inspected' },
  3: { label: 'Đang vận chuyển', color: 'yellow', en: 'InTransit' },
  4: { label: 'Đã nhận', color: 'teal', en: 'Delivered' },
  5: { label: 'Đã bán', color: 'green', en: 'Sold' },
  6: { label: 'Đã thu hồi', color: 'red', en: 'Recalled' },
  7: { label: 'Đã hủy', color: 'orange', en: 'Cancelled' },
};

export const STATUS_COLORS = {
  Created: 'bg-gray-100 text-gray-700',
  Produced: 'bg-blue-100 text-blue-700',
  Inspected: 'bg-indigo-100 text-indigo-700',
  InTransit: 'bg-yellow-100 text-yellow-700',
  Delivered: 'bg-teal-100 text-teal-700',
  Sold: 'bg-green-100 text-green-700',
  Recalled: 'bg-red-100 text-red-700',
  Cancelled: 'bg-orange-100 text-orange-700',
  pending: 'bg-yellow-100 text-yellow-700',
  synced: 'bg-green-100 text-green-700',
  failed: 'bg-red-100 text-red-700',
  skipped: 'bg-gray-100 text-gray-600',
  disabled: 'bg-gray-100 text-gray-500',
};

export const ROLE_LABELS = {
  admin: 'Quản trị viên',
  manufacturer: 'Nhà sản xuất',
  inspector: 'Đơn vị kiểm định',
  logistics: 'Đơn vị vận chuyển',
  pharmacy: 'Nhà thuốc',
};

export const RECORD_STATUSES_BY_ROLE = {
  manufacturer: ['Produced', 'Cancelled'],
  inspector: ['Inspected'],
  logistics: ['InTransit'],
  pharmacy: ['Delivered', 'Sold', 'Recalled'],
  admin: ['Produced', 'Inspected', 'InTransit', 'Delivered', 'Sold', 'Recalled', 'Cancelled'],
};
