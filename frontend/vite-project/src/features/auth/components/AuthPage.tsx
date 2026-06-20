import React, { useState } from 'react';
import { Eye, EyeOff, Database, Layers, Zap, Target, Loader2 } from 'lucide-react';
import { authApi, setToken } from '../../../services/api';
import './AuthPage.css';

interface AuthPageProps {
  onLogin: () => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({ onLogin }) => {
  const [mode, setMode] = useState<'signin' | 'signup'>('signin');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Sign In form state
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  // Sign Up additional fields
  const [fullName, setFullName] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    // Client-side validation for sign-up
    if (mode === 'signup') {
      if (password !== confirmPassword) {
        setError('Passwords do not match');
        return;
      }
      if (password.length < 6) {
        setError('Password must be at least 6 characters');
        return;
      }
    }

    setLoading(true);
    try {
      let response;
      if (mode === 'signup') {
        response = await authApi.signUp(fullName, email, password);
      } else {
        response = await authApi.signIn(email, password);
      }
      // Store JWT token and proceed
      setToken(response.access_token);
      onLogin();
    } catch (err: any) {
      setError(err.message || 'Something went wrong');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      {/* ===== Left Panel ===== */}
      <div className="auth-left">
        <div className="auth-brand">
          <div className="auth-brand-icon">
            <Database size={20} />
          </div>
          <div>
            <h1 className="auth-brand-name">RAG Assistant</h1>
            <p className="auth-brand-tagline">Knowledge-powered AI</p>
          </div>
        </div>

        <div className="auth-hero">
          <h2 className="auth-hero-title">
            Build your AI knowledge base from any source
          </h2>
          <p className="auth-hero-subtitle">
            Connect your documents, web pages, and PDFs to power accurate, context-aware AI conversations.
          </p>
        </div>

        <div className="auth-features">
          <div className="auth-feature-card">
            <div className="auth-feature-icon" style={{ background: 'rgba(124, 58, 237, 0.15)', color: '#a78bfa' }}>
              <Layers size={18} />
            </div>
            <div>
              <div className="auth-feature-title">Vector Store Integration</div>
              <div className="auth-feature-desc">Automatically index and retrieve relevant content</div>
            </div>
          </div>
          <div className="auth-feature-card">
            <div className="auth-feature-icon" style={{ background: 'rgba(59, 130, 246, 0.15)', color: '#60a5fa' }}>
              <Zap size={18} />
            </div>
            <div>
              <div className="auth-feature-title">Multi-LLM Support</div>
              <div className="auth-feature-desc">GPT-4, Claude, Gemini, LLaMA and more</div>
            </div>
          </div>
          <div className="auth-feature-card">
            <div className="auth-feature-icon" style={{ background: 'rgba(234, 179, 8, 0.15)', color: '#fbbf24' }}>
              <Target size={18} />
            </div>
            <div>
              <div className="auth-feature-title">Smart Retrieval</div>
              <div className="auth-feature-desc">Semantic search with contextual understanding</div>
            </div>
          </div>
        </div>

        <div className="auth-footer">
          © 2026 RAG Assistant. All rights reserved.
        </div>
      </div>

      {/* ===== Right Panel ===== */}
      <div className="auth-right">
        <div className="auth-form-container">
          {/* Header */}
          <div className="auth-form-header">
            <h2 className="auth-form-title">
              {mode === 'signin' ? 'Welcome back' : 'Create account'}
            </h2>
            <p className="auth-form-subtitle">
              {mode === 'signin'
                ? 'Sign in to your knowledge workspace'
                : 'Get started with your knowledge workspace'}
            </p>
          </div>

          {/* Tab switcher */}
          <div className="auth-tabs">
            <button
              className={`auth-tab ${mode === 'signin' ? 'active' : ''}`}
              onClick={() => { setMode('signin'); setError(''); }}
            >
              Sign In
            </button>
            <button
              className={`auth-tab ${mode === 'signup' ? 'active' : ''}`}
              onClick={() => { setMode('signup'); setError(''); }}
            >
              Sign Up
            </button>
          </div>

          {/* Error banner */}
          {error && (
            <div className="auth-error">
              {error}
            </div>
          )}

          {/* Form */}
          <form className="auth-form" onSubmit={handleSubmit}>
            {/* Sign Up: Full Name */}
            {mode === 'signup' && (
              <div className="auth-field">
                <label className="auth-label">Full Name</label>
                <input
                  type="text"
                  className="auth-input"
                  placeholder="John Doe"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
            )}

            <div className="auth-field">
              <label className="auth-label">Email</label>
              <input
                type="email"
                className="auth-input"
                placeholder="john@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="auth-field">
              <div className="auth-label-row">
                <label className="auth-label">Password</label>
                {mode === 'signin' && (
                  <button type="button" className="auth-forgot">
                    Forgot password?
                  </button>
                )}
              </div>
              <div className="auth-input-wrapper">
                <input
                  type={showPassword ? 'text' : 'password'}
                  className="auth-input auth-input-password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <button
                  type="button"
                  className="auth-eye-btn"
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {/* Sign Up: Confirm Password */}
            {mode === 'signup' && (
              <div className="auth-field">
                <label className="auth-label">Confirm Password</label>
                <div className="auth-input-wrapper">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    className="auth-input auth-input-password"
                    placeholder="••••••••"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    required
                  />
                </div>
              </div>
            )}

            <button type="submit" className="auth-submit-btn" disabled={loading}>
              {loading ? (
                <Loader2 size={18} className="auth-spinner" />
              ) : (
                mode === 'signin' ? 'Sign In' : 'Create Account'
              )}
            </button>
          </form>

          {/* Divider */}
          <div className="auth-divider">
            <span>or continue with</span>
          </div>

          {/* Social buttons (disabled) */}
          <div className="auth-social-buttons">
            <button className="auth-social-btn" disabled>
              <svg width="16" height="16" viewBox="0 0 24 24">
                <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 01-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" fill="#4285F4"/>
                <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
                <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
                <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
              </svg>
              Google
            </button>
            <button className="auth-social-btn" disabled>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z"/>
              </svg>
              GitHub
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
