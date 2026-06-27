import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ethers } from 'ethers';
import toast from 'react-hot-toast';
import { apiService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { CHAIN_ID, CHAIN_NAME, ROLE_LABELS } from '../config/contract';

export default function Login() {
  const [step, setStep] = useState('connect'); // connect | sign | done
  const [wallet, setWallet] = useState('');
  const [loginMessage, setLoginMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const connectWallet = async () => {
    if (!window.ethereum) {
      toast.error('Vui lòng cài MetaMask hoặc ví EVM tương thích');
      return;
    }
    setLoading(true);
    try {
      const provider = new ethers.BrowserProvider(window.ethereum);
      const accounts = await provider.send('eth_requestAccounts', []);
      const walletAddr = accounts[0];

      const network = await provider.getNetwork();
      if (Number(network.chainId) !== CHAIN_ID) {
        try {
          await window.ethereum.request({
            method: 'wallet_switchEthereumChain',
            params: [{ chainId: `0x${CHAIN_ID.toString(16)}` }],
          });
        } catch {
          toast.error(`Vui lòng chuyển sang mạng ${CHAIN_NAME}`);
          return;
        }
      }

      setWallet(walletAddr);
      const res = await apiService.getNonce(walletAddr);
      setLoginMessage(res.data.message);
      setStep('sign');
    } catch (err) {
      const msg = err?.response?.data?.message || err.message || 'Lỗi kết nối ví';
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  const signAndLogin = async () => {
    setLoading(true);
    try {
      const provider = new ethers.BrowserProvider(window.ethereum);
      const signer = await provider.getSigner();
      const signature = await signer.signMessage(loginMessage);

      const res = await apiService.login(wallet, signature);
      login({ access: res.data.access, refresh: res.data.refresh }, res.data.user);
      toast.success(`Đăng nhập thành công! Vai trò: ${ROLE_LABELS[res.data.role] || res.data.role}`);
      navigate('/medicines');
    } catch (err) {
      const msg = err?.response?.data?.message || err.message || 'Lỗi đăng nhập';
      toast.error(msg);
      setStep('connect');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-900 via-blue-800 to-blue-700 flex items-center justify-center px-4">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md p-8">
        <div className="text-center mb-8">
          <span className="text-5xl">💊</span>
          <h1 className="mt-4 text-2xl font-bold text-gray-900">TraceMed</h1>
          <p className="mt-1 text-sm text-gray-500">Hệ thống truy xuất nguồn gốc thuốc trên Blockchain</p>
        </div>

        {step === 'connect' && (
          <div className="space-y-4">
            <div className="bg-blue-50 rounded-lg p-4 text-sm text-blue-800">
              <p className="font-medium mb-1">Yêu cầu:</p>
              <ul className="list-disc list-inside space-y-1 text-blue-700">
                <li>Cài MetaMask hoặc ví EVM</li>
                <li>Kết nối mạng <strong>{CHAIN_NAME}</strong></li>
                <li>Ví phải được cấp role bởi quản trị viên</li>
              </ul>
            </div>
            <button
              onClick={connectWallet}
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors flex items-center justify-center gap-2"
            >
              {loading ? (
                <><span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> Đang kết nối...</>
              ) : (
                <><span>🦊</span> Kết nối MetaMask</>
              )}
            </button>
          </div>
        )}

        {step === 'sign' && (
          <div className="space-y-4">
            <div className="bg-gray-50 rounded-lg p-3">
              <p className="text-xs text-gray-500 mb-1">Địa chỉ ví</p>
              <p className="font-mono text-sm text-gray-800 break-all">{wallet}</p>
            </div>
            <div className="bg-gray-50 rounded-lg p-3">
              <p className="text-xs text-gray-500 mb-1">Message cần ký</p>
              <pre className="text-xs text-gray-700 whitespace-pre-wrap break-all">{loginMessage}</pre>
            </div>
            <p className="text-sm text-gray-600 text-center">
              Ký message này bằng MetaMask để xác thực danh tính (không tốn gas)
            </p>
            <button
              onClick={signAndLogin}
              disabled={loading}
              className="w-full bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white font-semibold py-3 rounded-lg transition-colors flex items-center justify-center gap-2"
            >
              {loading ? (
                <><span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> Đang ký...</>
              ) : (
                <><span>✍️</span> Ký và đăng nhập</>
              )}
            </button>
            <button
              onClick={() => setStep('connect')}
              className="w-full text-gray-500 hover:text-gray-700 text-sm py-2"
            >
              ← Quay lại
            </button>
          </div>
        )}

        <div className="mt-6 pt-4 border-t border-gray-100">
          <p className="text-center text-xs text-gray-400">
            Mạng: {CHAIN_NAME} (Chain ID: {CHAIN_ID})
          </p>
        </div>
      </div>
    </div>
  );
}
