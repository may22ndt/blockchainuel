import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { ROLE_LABELS } from '../config/contract';

export default function Navbar() {
  const { user, logout, isAdmin, isManufacturer, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const navLink = (to, label) => {
    const active = location.pathname.startsWith(to);
    return (
      <Link
        to={to}
        className={`px-3 py-2 rounded-md text-sm font-medium transition-colors ${
          active ? 'bg-blue-700 text-white' : 'text-blue-100 hover:bg-blue-700 hover:text-white'
        }`}
      >
        {label}
      </Link>
    );
  };

  const shortAddr = user?.wallet_address
    ? `${user.wallet_address.slice(0, 6)}...${user.wallet_address.slice(-4)}`
    : '';

  return (
    <nav className="bg-blue-800 shadow-lg">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          <div className="flex items-center gap-8">
            <Link to="/" className="flex items-center gap-2">
              <span className="text-2xl">💊</span>
              <span className="text-white font-bold text-xl">TraceMed</span>
            </Link>
            <div className="hidden md:flex items-center gap-1">
              {navLink('/medicines', 'Thuốc')}
              {navLink('/search', 'Tìm kiếm')}
              {navLink('/blockchain', 'Blockchain')}
              {isAuthenticated() && navLink('/records/create', 'Tạo Record')}
              {(isAdmin() || isManufacturer()) && navLink('/medicines/create', 'Thêm thuốc')}
              {isAdmin() && navLink('/admin/roles', 'Quản lý role')}
            </div>
          </div>
          <div className="flex items-center gap-3">
            {isAuthenticated() ? (
              <>
                <div className="hidden md:flex flex-col items-end">
                  <span className="text-white text-xs font-medium">
                    {ROLE_LABELS[user?.roles?.[0]] || user?.roles?.[0]}
                  </span>
                  <span className="text-blue-200 text-xs font-mono">{shortAddr}</span>
                </div>
                <button
                  onClick={handleLogout}
                  className="bg-blue-600 hover:bg-blue-500 text-white px-3 py-1.5 rounded-md text-sm font-medium transition-colors"
                >
                  Đăng xuất
                </button>
              </>
            ) : (
              <Link
                to="/login"
                className="bg-white text-blue-800 hover:bg-blue-50 px-4 py-1.5 rounded-md text-sm font-semibold transition-colors"
              >
                Kết nối ví
              </Link>
            )}
            <button
              className="md:hidden text-white"
              onClick={() => setMenuOpen(!menuOpen)}
            >
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d={menuOpen ? 'M6 18L18 6M6 6l12 12' : 'M4 6h16M4 12h16M4 18h16'} />
              </svg>
            </button>
          </div>
        </div>
        {menuOpen && (
          <div className="md:hidden pb-3 flex flex-col gap-1">
            {navLink('/medicines', 'Thuốc')}
            {navLink('/search', 'Tìm kiếm')}
            {navLink('/blockchain', 'Blockchain')}
            {isAuthenticated() && navLink('/records/create', 'Tạo Record')}
            {(isAdmin() || isManufacturer()) && navLink('/medicines/create', 'Thêm thuốc')}
            {isAdmin() && navLink('/admin/roles', 'Quản lý role')}
          </div>
        )}
      </div>
    </nav>
  );
}
