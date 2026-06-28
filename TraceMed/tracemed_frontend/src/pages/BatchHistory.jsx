import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { QRCodeSVG } from 'qrcode.react';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { ETHERSCAN_BASE_URL, STAGE_MAP } from '../config/contract';
import toast from 'react-hot-toast';

const formatTs = (ts) => {
  if (!ts) return '-';
  if (typeof ts === 'number') return new Date(ts * 1000).toLocaleString('vi-VN');
  return new Date(ts).toLocaleString('vi-VN');
};

export default function BatchHistory() {
  const { batchNumber } = useParams();
  const [data, setData] = useState(null);
  const [qrData, setQrData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAll = async () => {
      setLoading(true);
      try {
        const [histRes, qrRes] = await Promise.allSettled([
          apiService.getBatchHistory(batchNumber),
          apiService.getBatchQR(batchNumber),
        ]);
        if (histRes.status === 'fulfilled') setData(histRes.value.data);
        if (qrRes.status === 'fulfilled') setQrData(qrRes.value.data);
        else toast.error('Không tìm thấy lô: ' + batchNumber);
      } catch {
        toast.error('Lỗi tải dữ liệu lô thuốc');
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, [batchNumber]);

  if (loading) return <LoadingSpinner />;

  // For mobile QR scanning: replace localhost with actual IP if needed
  const defaultBase = window.location.origin.replace('localhost', window.location.hostname);
  const [qrBase, setQrBase] = React.useState(defaultBase);
  const qrUrl = `${qrBase}/batch/${batchNumber}`;

  return (
    <div>
      <div className="flex items-center gap-2 mb-6">
        <Link to="/medicines" className="text-blue-600 hover:underline text-sm">← Danh sách thuốc</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">Lô: {batchNumber}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-5">
          {/* Medicine info */}
          {(data?.medicine || qrData) && (
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <h1 className="text-lg font-bold text-gray-900 mb-3">
                {qrData?.name || data?.medicine?.name}
              </h1>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3 text-sm">
                <div>
                  <p className="text-xs text-gray-500">Số lô</p>
                  <p className="font-medium">{batchNumber}</p>
                </div>
                <div>
                  <p className="text-xs text-gray-500">Trạng thái</p>
                  <StatusBadge status={qrData?.status || data?.medicine?.status} />
                </div>
                {qrData?.manufacturer && (
                  <div>
                    <p className="text-xs text-gray-500">Nhà sản xuất</p>
                    <p>{qrData.manufacturer}</p>
                  </div>
                )}
                {qrData?.expiration_date && (
                  <div>
                    <p className="text-xs text-gray-500">Hạn sử dụng</p>
                    <p>{qrData.expiration_date}</p>
                  </div>
                )}
                {qrData?.quality_status && (
                  <div>
                    <p className="text-xs text-gray-500">Chất lượng</p>
                    <p>{qrData.quality_status}</p>
                  </div>
                )}
                {qrData?.blockchain_lot_id && (
                  <div>
                    <p className="text-xs text-gray-500">Lot ID on-chain</p>
                    <Link to={`/blockchain/lots/${qrData.blockchain_lot_id}`}
                      className="text-blue-600 hover:underline font-mono text-xs">
                      #{qrData.blockchain_lot_id}
                    </Link>
                  </div>
                )}
              </div>
              {qrData?.blockchain_tx_url && (
                <div className="mt-3 pt-3 border-t border-gray-100 flex gap-3 text-xs">
                  <a href={qrData.blockchain_tx_url} target="_blank" rel="noreferrer"
                    className="text-blue-500 hover:underline">TX trên Etherscan →</a>
                  <a href={qrData.contract_url} target="_blank" rel="noreferrer"
                    className="text-blue-500 hover:underline">Contract →</a>
                </div>
              )}
            </div>
          )}

          {/* Timeline */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-base font-semibold text-gray-800 mb-4">
              Lịch sử hành trình
              {data && (
                <span className="ml-2 text-sm font-normal text-gray-400">
                  ({data.backend_history_count} backend + {data.blockchain_history_count} blockchain)
                </span>
              )}
            </h2>
            {!data?.history?.length ? (
              <p className="text-sm text-gray-400">Chưa có lịch sử</p>
            ) : (
              <ol className="relative border-l border-gray-200 space-y-5 ml-3">
                {data.history.map((item, i) => (
                  <li key={item._id || i} className="ml-6">
                    <span className={`absolute -left-3 w-6 h-6 rounded-full flex items-center justify-center text-xs ${
                      item.source === 'blockchain' ? 'bg-blue-100 text-blue-700' : 'bg-gray-100 text-gray-600'
                    }`}>
                      {item.source === 'blockchain' ? '⛓' : '📋'}
                    </span>
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <StatusBadge status={item.stage_text || item.status} />
                        <span className="text-xs text-gray-400">{formatTs(item.timestamp)}</span>
                        <span className={`text-xs px-1.5 py-0.5 rounded ${
                          item.source === 'blockchain'
                            ? 'bg-blue-50 text-blue-600'
                            : 'bg-gray-50 text-gray-500'
                        }`}>
                          {item.source === 'blockchain' ? 'Blockchain' : 'Backend'}
                        </span>
                      </div>
                      {item.location && <p className="text-sm text-gray-700 mt-1">{item.location}</p>}
                      {item.note && <p className="text-xs text-gray-500">{item.note}</p>}
                      {item.tx_hash && (
                        <a
                          href={`${ETHERSCAN_BASE_URL}/tx/${item.tx_hash}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-xs font-mono text-blue-400 hover:underline"
                        >
                          {item.tx_hash.slice(0, 20)}...
                        </a>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>

        {/* QR Code */}
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-gray-200 p-5 text-center">
            <h2 className="text-base font-semibold text-gray-800 mb-3">QR Code tra cứu</h2>
            <div className="flex justify-center mb-3">
              <QRCodeSVG value={qrUrl} size={160} level="H" includeMargin />
            </div>
            <p className="text-xs text-gray-400 mb-3">Quét bằng điện thoại để xem lô {batchNumber}</p>

            {/* IP input for mobile access */}
            <div className="text-left mb-2">
              <p className="text-xs text-gray-500 mb-1">
                📱 Để điện thoại quét được — nhập IP máy tính:
              </p>
              <div className="flex gap-1">
                <input
                  value={qrBase}
                  onChange={e => setQrBase(e.target.value.replace(/\/$/, ''))}
                  placeholder="http://192.168.1.x:5173"
                  className="flex-1 border border-gray-300 rounded px-2 py-1 text-xs font-mono focus:outline-none focus:ring-1 focus:ring-blue-400"
                />
              </div>
              <p className="text-[10px] text-gray-400 mt-0.5">
                Tìm IP: <code>ipconfig</code> (Windows) hoặc <code>ifconfig</code> (Mac/Linux)
              </p>
            </div>

            <a href={qrUrl} className="text-xs text-blue-500 hover:underline break-all">
              {qrUrl}
            </a>
          </div>

          {qrData?.blockchain_verification && (
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <h2 className="text-base font-semibold text-gray-800 mb-3">Xác minh Blockchain</h2>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-500">Đồng bộ</span>
                  <StatusBadge status={qrData.blockchain_verification.sync_status} />
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Có TX</span>
                  <span className={qrData.blockchain_verification.has_tx ? 'text-green-600' : 'text-red-500'}>
                    {qrData.blockchain_verification.has_tx ? '✓' : '✗'}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Có Lot ID</span>
                  <span className={qrData.blockchain_verification.has_lot_id ? 'text-green-600' : 'text-red-500'}>
                    {qrData.blockchain_verification.has_lot_id ? '✓' : '✗'}
                  </span>
                </div>
              </div>
            </div>
          )}

          <Link
            to={`/records/create?batch=${batchNumber}`}
            className="block w-full text-center bg-blue-600 hover:bg-blue-700 text-white py-2.5 rounded-lg text-sm font-medium transition-colors"
          >
            ➕ Cập nhật trạng thái lô
          </Link>
        </div>
      </div>
    </div>
  );
}
