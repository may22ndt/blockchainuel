import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { apiService } from '../services/api';
import StatusBadge from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { ETHERSCAN_BASE_URL, STAGE_MAP } from '../config/contract';

const formatTs = (ts) => ts ? new Date(ts * 1000).toLocaleString('vi-VN') : '-';

export default function BlockchainLot() {
  const { lotId } = useParams();
  const [lot, setLot] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetch = async () => {
      setLoading(true);
      try {
        const [lotRes, histRes] = await Promise.allSettled([
          apiService.getBlockchainLot(lotId),
          apiService.getBlockchainLotHistory(lotId),
        ]);
        if (lotRes.status === 'fulfilled') setLot(lotRes.value.data);
        if (histRes.status === 'fulfilled') setHistory(histRes.value.data || []);
      } finally {
        setLoading(false);
      }
    };
    fetch();
  }, [lotId]);

  if (loading) return <LoadingSpinner />;

  const stageInfo = lot ? STAGE_MAP[lot.stage] : null;

  return (
    <div>
      <div className="flex items-center gap-2 mb-6">
        <Link to="/blockchain" className="text-blue-600 hover:underline text-sm">← Blockchain</Link>
        <span className="text-gray-300">/</span>
        <span className="text-sm text-gray-600">Lot #{lotId}</span>
      </div>

      <h1 className="text-2xl font-bold text-gray-900 mb-6">Lot on-chain #{lotId}</h1>

      {lot && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-base font-semibold text-gray-800 mb-3">Thông tin lô</h2>
            <div className="space-y-3 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Lot ID</span>
                <span className="font-mono font-bold">#{lot.lot_id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Tên</span>
                <span className="font-medium">{lot.name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Giai đoạn</span>
                {stageInfo ? (
                  <span>{stageInfo.label} ({lot.stage_text})</span>
                ) : (
                  <StatusBadge status={lot.stage_text} />
                )}
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">ID Nhà SX</span>
                <span className="font-mono">{lot.manufacturer_id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">ID Đơn vị KĐ</span>
                <span className="font-mono">{lot.inspector_id || '-'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">ID Đơn vị VC</span>
                <span className="font-mono">{lot.logistics_id || '-'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">ID Nhà thuốc</span>
                <span className="font-mono">{lot.pharmacy_id || '-'}</span>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-base font-semibold text-gray-800 mb-3">Hành trình on-chain ({history.length} events)</h2>
            {history.length === 0 ? (
              <p className="text-sm text-gray-400">Chưa có event được sync</p>
            ) : (
              <ol className="relative border-l border-blue-200 space-y-4 ml-3">
                {history.map((ev, i) => (
                  <li key={ev._id || i} className="ml-6">
                    <span className="absolute -left-3 w-6 h-6 rounded-full bg-blue-100 text-blue-700 text-xs flex items-center justify-center">
                      ⛓
                    </span>
                    <div>
                      <div className="flex items-center gap-2">
                        <StatusBadge status={ev.stage_text} />
                        <span className="text-xs text-gray-400">{formatTs(ev.timestamp)}</span>
                      </div>
                      {ev.tx_hash && (
                        <a
                          href={`${ETHERSCAN_BASE_URL}/tx/${ev.tx_hash}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-xs font-mono text-blue-400 hover:underline"
                        >
                          {ev.tx_hash.slice(0, 22)}...
                        </a>
                      )}
                      <p className="text-xs text-gray-400">Block #{ev.block_number}</p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>
      )}

      {!lot && !loading && (
        <div className="text-center py-12 text-gray-400">
          <p className="text-3xl mb-2">🔍</p>
          <p>Không tìm thấy lot #{lotId} on-chain</p>
        </div>
      )}
    </div>
  );
}
