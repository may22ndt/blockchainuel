import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { apiService } from '../services/api';

const AuthContext = createContext(null);

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(() => localStorage.getItem('tracemed_access'));
  const [refreshToken, setRefreshToken] = useState(() => localStorage.getItem('tracemed_refresh'));
  const [loading, setLoading] = useState(true);

  const logout = useCallback(() => {
    setUser(null);
    setAccessToken(null);
    setRefreshToken(null);
    localStorage.removeItem('tracemed_access');
    localStorage.removeItem('tracemed_refresh');
  }, []);

  const login = useCallback((tokens, userData) => {
    setAccessToken(tokens.access);
    setRefreshToken(tokens.refresh);
    setUser(userData);
    localStorage.setItem('tracemed_access', tokens.access);
    localStorage.setItem('tracemed_refresh', tokens.refresh);
  }, []);

  useEffect(() => {
    if (!accessToken) {
      setLoading(false);
      return;
    }
    apiService.getMe(accessToken)
      .then((res) => setUser(res.data))
      .catch(() => logout())
      .finally(() => setLoading(false));
  }, [accessToken, logout]);

  const hasRole = (role) => user?.roles?.includes(role) ?? false;
  const isAdmin = () => hasRole('admin');
  const isManufacturer = () => hasRole('manufacturer');
  const isInspector = () => hasRole('inspector');
  const isLogistics = () => hasRole('logistics');
  const isPharmacy = () => hasRole('pharmacy');
  const isAuthenticated = () => !!user && !!accessToken;

  return (
    <AuthContext.Provider value={{
      user, accessToken, refreshToken, loading,
      login, logout,
      hasRole, isAdmin, isManufacturer, isInspector, isLogistics, isPharmacy,
      isAuthenticated,
    }}>
      {children}
    </AuthContext.Provider>
  );
}
