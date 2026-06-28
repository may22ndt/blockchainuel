import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import LoadingSpinner from './LoadingSpinner';

export default function ProtectedRoute({ children, requiredRole, excludedRoles = [] }) {
  const { loading, isAuthenticated, hasRole, user } = useAuth();

  if (loading) return <LoadingSpinner />;
  if (!isAuthenticated()) return <Navigate to="/login" replace />;

  if (requiredRole && !hasRole(requiredRole)) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <div className="text-center">
          <p className="text-5xl font-bold text-gray-200 mb-3">403</p>
          <p className="text-gray-500 font-medium">Bạn không có quyền truy cập trang này.</p>
          <p className="text-sm text-gray-400 mt-1">Yêu cầu role: <strong>{requiredRole}</strong></p>
        </div>
      </div>
    );
  }

  const userRoles = user?.roles || [];
  const blocked = excludedRoles.some(r => userRoles.includes(r));
  if (blocked) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        <div className="text-center">
          <p className="text-5xl font-bold text-gray-200 mb-3">🚫</p>
          <p className="text-gray-600 font-medium">Chức năng này không dành cho role của bạn.</p>
          <p className="text-sm text-gray-400 mt-1">Admin chỉ có quyền quản lý role.</p>
        </div>
      </div>
    );
  }

  return children;
}
