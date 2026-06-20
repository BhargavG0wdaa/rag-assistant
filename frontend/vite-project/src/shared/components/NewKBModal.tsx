import React, { useState, useRef, useEffect } from 'react';
import { BookOpen } from 'lucide-react';
import { dataApi } from '../../services/api';

interface NewKBModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (name: string) => void;
}

export const NewKBModal: React.FC<NewKBModalProps> = ({ isOpen, onClose, onConfirm }) => {
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Focus input when modal opens
  useEffect(() => {
    if (isOpen) {
      setName('');
      setError(null);
      setChecking(false);
      setTimeout(() => inputRef.current?.focus(), 100);
    }
  }, [isOpen]);

  // Close on Escape
  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) document.addEventListener('keydown', handleEsc);
    return () => document.removeEventListener('keydown', handleEsc);
  }, [isOpen, onClose]);

  // Debounced duplicate check
  const checkName = (value: string) => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    const trimmed = value.trim();
    if (!trimmed) {
      setError(null);
      setChecking(false);
      return;
    }
    setChecking(true);
    debounceRef.current = setTimeout(async () => {
      try {
        const { exists } = await dataApi.checkProjectName(trimmed);
        if (exists) {
          setError('A knowledge base with this name already exists. Please choose a different name.');
        } else {
          setError(null);
        }
      } catch {
        // If check fails, let the backend create-call catch it
        setError(null);
      } finally {
        setChecking(false);
      }
    }, 400);
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setName(value);
    setError(null);
    checkName(value);
  };

  const handleSubmit = async () => {
    const trimmed = name.trim();
    if (!trimmed) {
      setError('Please enter a name for your knowledge base.');
      return;
    }
    if (error) return; // don't submit if there's a validation error

    // One final check before creating
    setChecking(true);
    try {
      const { exists } = await dataApi.checkProjectName(trimmed);
      if (exists) {
        setError('A knowledge base with this name already exists. Please choose a different name.');
        setChecking(false);
        return;
      }
    } catch {
      // Proceed anyway; backend will reject if duplicate
    }
    setChecking(false);
    onConfirm(trimmed);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleSubmit();
    }
  };

  if (!isOpen) return null;

  return (
    <div style={overlayStyle} onClick={onClose}>
      <div style={modalStyle} onClick={(e) => e.stopPropagation()}>
        <div style={iconContainerStyle}>
          <div style={iconBgStyle}>
            <BookOpen size={28} style={{ color: 'var(--accent-blue-solid)' }} />
          </div>
        </div>
        <h3 style={titleStyle}>Create Knowledge Base</h3>
        <p style={descStyle}>
          Give your knowledge base a unique name to get started.
        </p>

        <div style={inputWrapperStyle}>
          <input
            ref={inputRef}
            type="text"
            value={name}
            onChange={handleChange}
            onKeyDown={handleKeyDown}
            placeholder="e.g. Machine Learning Basics"
            style={{
              ...inputStyle,
              borderColor: error ? '#ef4444' : 'var(--border-light)',
            }}
            maxLength={100}
          />
          {error && <p style={errorStyle}>{error}</p>}
        </div>

        <div style={buttonContainerStyle}>
          <button style={cancelBtnStyle} onClick={onClose}>
            Cancel
          </button>
          <button
            style={{
              ...createBtnStyle,
              opacity: !name.trim() || !!error || checking ? 0.5 : 1,
              cursor: !name.trim() || !!error || checking ? 'not-allowed' : 'pointer',
            }}
            onClick={handleSubmit}
            disabled={!name.trim() || !!error || checking}
          >
            {checking ? 'Checking…' : 'Create'}
          </button>
        </div>
      </div>
    </div>
  );
};

/* ── Styles ──────────────────────────────────────────────────── */

const overlayStyle: React.CSSProperties = {
  position: 'fixed',
  inset: 0,
  background: 'rgba(0, 0, 0, 0.6)',
  backdropFilter: 'blur(4px)',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  zIndex: 1000,
  animation: 'fadeIn 0.15s ease',
};

const modalStyle: React.CSSProperties = {
  background: 'var(--bg-tertiary)',
  borderRadius: 'var(--radius-lg)',
  border: '1px solid var(--border-light)',
  width: '100%',
  maxWidth: 420,
  padding: '28px 24px 24px',
  boxShadow: 'var(--shadow-modal)',
  animation: 'scaleIn 0.15s ease',
  textAlign: 'center',
};

const iconContainerStyle: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'center',
  marginBottom: '16px',
};

const iconBgStyle: React.CSSProperties = {
  width: 56,
  height: 56,
  borderRadius: '50%',
  background: 'rgba(59, 130, 246, 0.1)',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
};

const titleStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-lg)',
  fontWeight: 600,
  color: 'var(--text-primary)',
  marginBottom: '6px',
};

const descStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-sm)',
  color: 'var(--text-secondary)',
  marginBottom: '20px',
  lineHeight: 1.5,
};

const inputWrapperStyle: React.CSSProperties = {
  textAlign: 'left',
  marginBottom: '20px',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '10px 14px',
  fontSize: 'var(--font-size-md)',
  fontFamily: 'var(--font-family)',
  background: 'var(--bg-primary)',
  border: '1px solid var(--border-light)',
  borderRadius: 'var(--radius-md)',
  color: 'var(--text-primary)',
  outline: 'none',
  transition: 'border-color 0.15s ease',
  boxSizing: 'border-box',
};

const errorStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-xs)',
  color: '#ef4444',
  marginTop: '6px',
  lineHeight: 1.4,
};

const buttonContainerStyle: React.CSSProperties = {
  display: 'flex',
  gap: '12px',
  justifyContent: 'center',
};

const cancelBtnStyle: React.CSSProperties = {
  padding: '10px 20px',
  fontSize: 'var(--font-size-sm)',
  fontWeight: 500,
  background: 'var(--bg-surface-hover)',
  color: 'var(--text-secondary)',
  border: 'none',
  borderRadius: 'var(--radius-md)',
  cursor: 'pointer',
  transition: 'all 0.15s ease',
};

const createBtnStyle: React.CSSProperties = {
  padding: '10px 24px',
  fontSize: 'var(--font-size-sm)',
  fontWeight: 500,
  background: 'var(--accent-blue-solid)',
  color: 'white',
  border: 'none',
  borderRadius: 'var(--radius-md)',
  cursor: 'pointer',
  transition: 'all 0.15s ease',
};
