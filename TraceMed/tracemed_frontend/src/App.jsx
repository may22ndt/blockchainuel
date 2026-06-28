import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';

import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Search from './pages/Search';
import Medicines from './pages/Medicines';
import MedicineDetail from './pages/MedicineDetail';
import MedicineCreate from './pages/MedicineCreate';
import BatchHistory from './pages/BatchHistory';
import RecordCreate from './pages/RecordCreate';
import BlockchainStatus from './pages/BlockchainStatus';
import BlockchainEvents from './pages/BlockchainEvents';
import BlockchainAudit from './pages/BlockchainAudit';
import BlockchainLot from './pages/BlockchainLot';
import RoleManagement from './pages/RoleManagement';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public login page (no layout) */}
          <Route path="/login" element={<Login />} />

          {/* All other routes use Layout */}
          <Route path="/*" element={
            <Layout>
              <Routes>
                <Route path="/" element={<Navigate to="/medicines" replace />} />
                <Route path="/search" element={<Search />} />

                {/* Medicine routes */}
                <Route path="/medicines" element={<Medicines />} />
                <Route path="/medicines/:id" element={<MedicineDetail />} />
                <Route path="/medicines/create" element={
                  <ProtectedRoute excludedRoles={['admin']}><MedicineCreate /></ProtectedRoute>
                } />

                {/* Batch — public, no login required for QR scanning */}
                <Route path="/batch/:batchNumber" element={<BatchHistory />} />

                {/* Records */}
                <Route path="/records/create" element={
                  <ProtectedRoute excludedRoles={['admin']}><RecordCreate /></ProtectedRoute>
                } />

                {/* Dashboard */}
                <Route path="/dashboard" element={
                  <ProtectedRoute><Dashboard /></ProtectedRoute>
                } />

                {/* Blockchain */}
                <Route path="/blockchain" element={<BlockchainStatus />} />
                <Route path="/blockchain/events" element={<BlockchainEvents />} />
                <Route path="/blockchain/audit" element={<BlockchainAudit />} />
                <Route path="/blockchain/lots/:lotId" element={<BlockchainLot />} />

                {/* Admin */}
                <Route path="/admin/roles" element={
                  <ProtectedRoute requiredRole="admin"><RoleManagement /></ProtectedRoute>
                } />

                {/* 404 */}
                <Route path="*" element={
                  <div className="text-center py-20">
                    <p className="text-4xl font-bold text-gray-300 mb-2">404</p>
                    <p className="text-gray-500">Trang không tồn tại</p>
                  </div>
                } />
              </Routes>
            </Layout>
          } />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
